import os
import sys
import traceback
from datetime import datetime, timezone
from logger.downloadlogger import Logger
from datamanager.dbmanager import DBManager
from datamanager.project import Project
from datamanager.mongomanager import MongoDBManager
from downloader.githubgraphqldownloader import GithubGraphQLDownloader
from helpers import get_number_of, parse_item, print_usage, read_file_in_lines
from config import GitHubAuthToken, organizations, verbose, update_existing_projects, use_database, \
	download_fields, download_views, download_items, download_status_updates

RATE_LIMIT = "rateLimit { cost remaining resetAt }"
PAGE_INFO = "pageInfo { hasNextPage endCursor }"
FIELD_NAME = "field { ... on ProjectV2FieldCommon { name } }"

PROJECTS_QUERY = """
query($org: String!, $cursor: String) {
  %s
  organization(login: $org) {
    projectsV2(first: 50, after: $cursor) {
      %s
      nodes { id number title shortDescription readme public closed closedAt createdAt updatedAt url creator { login } }
    }
  }
}""" % (RATE_LIMIT, PAGE_INFO)

PROJECTS_COUNT_QUERY = """
query($org: String!) {
  %s
  organization(login: $org) { projectsV2(first: 1) { totalCount } }
}""" % RATE_LIMIT

STATS_QUERY = """
query($id: ID!) {
  %s
  node(id: $id) { ... on ProjectV2 {
    fields(first: 1) { totalCount } views(first: 1) { totalCount }
    items(first: 1) { totalCount } statusUpdates(first: 1) { totalCount }
  } }
}""" % RATE_LIMIT

FIELDS_QUERY = """
query($id: ID!, $cursor: String) {
  %s
  node(id: $id) { ... on ProjectV2 {
    fields(first: 50, after: $cursor) {
      %s
      nodes {
        __typename
        ... on ProjectV2FieldCommon { id name dataType createdAt updatedAt }
        ... on ProjectV2SingleSelectField { options { id name color description } }
        ... on ProjectV2IterationField { configuration { duration startDay
          iterations { id title startDate duration } completedIterations { id title startDate duration } } }
      }
    }
  } }
}""" % (RATE_LIMIT, PAGE_INFO)

VIEWS_QUERY = """
query($id: ID!, $cursor: String) {
  %s
  node(id: $id) { ... on ProjectV2 {
    views(first: 50, after: $cursor) {
      %s
      nodes { id name number layout filter createdAt updatedAt }
    }
  } }
}""" % (RATE_LIMIT, PAGE_INFO)

STATUS_UPDATES_QUERY = """
query($id: ID!, $cursor: String) {
  %s
  node(id: $id) { ... on ProjectV2 {
    statusUpdates(first: 50, after: $cursor) {
      %s
      nodes { id body status startDate targetDate createdAt updatedAt creator { login } }
    }
  } }
}""" % (RATE_LIMIT, PAGE_INFO)

ITEMS_QUERY = """
query($id: ID!, $cursor: String) {
  %s
  node(id: $id) { ... on ProjectV2 {
    items(first: 50, after: $cursor) {
      %s
      nodes {
        id type isArchived createdAt updatedAt
        content {
          __typename
          ... on Issue { databaseId number repository { nameWithOwner } }
          ... on PullRequest { databaseId number repository { nameWithOwner } }
          ... on DraftIssue { id title body createdAt updatedAt creator { login } }
        }
        fieldValues(first: 30) { nodes {
          __typename
          ... on ProjectV2ItemFieldTextValue { text %s }
          ... on ProjectV2ItemFieldNumberValue { number %s }
          ... on ProjectV2ItemFieldDateValue { date %s }
          ... on ProjectV2ItemFieldSingleSelectValue { name %s }
          ... on ProjectV2ItemFieldIterationValue { title %s }
          ... on ProjectV2ItemFieldLabelValue { labels(first: 20) { nodes { name } } %s }
          ... on ProjectV2ItemFieldUserValue { users(first: 20) { nodes { login } } %s }
          ... on ProjectV2ItemFieldMilestoneValue { milestone { number title } %s }
          ... on ProjectV2ItemFieldRepositoryValue { repository { nameWithOwner } %s }
        } }
      }
    }
  } }
}""" % ((RATE_LIMIT, PAGE_INFO) + (FIELD_NAME,) * 9)

# Initialize all required objects
db = MongoDBManager() if use_database == 'mongo' else DBManager()
lg = Logger(verbose)
gd = GithubGraphQLDownloader(GitHubAuthToken)

def download_project(org, info):
	"""
	Downloads all the data of a project of an organization.

	:param org: the login of the organization that owns the project.
	:param info: the info of the project, as returned in the list of projects of the organization.
	"""
	project_key = org + "_" + str(info["number"])
	project_id = info["id"]
	node_variables = {"id": project_id}

	lg.log_action("Downloading project " + project_key + " (" + str(info["title"]) + ")")
	if db.project_exists(project_key):
		if update_existing_projects:
			lg.log_action("Project already exists! Updating...")
		elif db.project_crawl_complete(project_key):
			lg.log_action("Project already exists and was completely downloaded! Skipping...")
			return
		else:
			lg.log_action("Project already exists but its last crawl was incomplete! Resuming...")

	db.initialize_write_to_disk(project_key)

	project = Project()
	crawldatetime = datetime.now(timezone.utc).replace(microsecond = 0)
	lastcrawlcomplete = False
	try:
		info["org"] = org
		info["project_key"] = project_key
		info["creator"] = info["creator"]["login"] if info.get("creator") else None
		project.add_info(info)
		# Mark the crawl as incomplete right away, so that a process that is killed cannot leave a stale
		# "complete" flag from a previous crawl behind.
		project["info"]["lastcrawlcomplete"] = False
		db.write_project_info_to_disk(project_key, project["info"])

		def tag(document):
			document["project_id"] = project_id
			document["project_key"] = project_key
			document["org"] = org
			return document

		lg.start_action("Retrieving project statistics...")
		stats = gd.download_object(STATS_QUERY, node_variables)["node"]
		lg.end_action()

		if download_fields:
			lg.start_action("Retrieving fields...", stats["fields"]["totalCount"])
			for field in gd.download_paginated_object(FIELDS_QUERY, node_variables, ["node", "fields"]):
				project.add_field(tag(field))
				db.write_project_field_to_disk(project_key, field)
				lg.step_action()
			lg.end_action()

		if download_views:
			lg.start_action("Retrieving views...", stats["views"]["totalCount"])
			for view in gd.download_paginated_object(VIEWS_QUERY, node_variables, ["node", "views"]):
				project.add_view(tag(view))
				db.write_project_view_to_disk(project_key, view)
				lg.step_action()
			lg.end_action()

		if download_items:
			lg.start_action("Retrieving items...", stats["items"]["totalCount"])
			for item in gd.download_paginated_object(ITEMS_QUERY, node_variables, ["node", "items"]):
				item = tag(parse_item(item))
				item["lastseen"] = crawldatetime
				item["removed"] = False
				project.add_item(item)
				db.write_project_item_to_disk(project_key, item)
				lg.step_action()
			lg.end_action()

		if download_status_updates:
			lg.start_action("Retrieving status updates...", stats["statusUpdates"]["totalCount"])
			for status_update in gd.download_paginated_object(STATUS_UPDATES_QUERY, node_variables, ["node", "statusUpdates"]):
				status_update["creator"] = status_update["creator"]["login"] if status_update.get("creator") else None
				project.add_status_update(tag(status_update))
				db.write_project_status_update_to_disk(project_key, status_update)
				lg.step_action()
			lg.end_action()

		lastcrawlcomplete = True
	except Exception:
		# Catch any exception and print it before exiting
		lastcrawlcomplete = False
		sys.exit(traceback.format_exc())
	finally:
		# This line of code is always executed even if an exception occurs
		db.finalize_write_to_disk(project_key, project, crawldatetime, lastcrawlcomplete)

def download_organization(org):
	"""
	Downloads all the projects of an organization.

	:param org: the login of the organization.
	"""
	lg.log_action("Downloading the projects of organization " + org)
	gd.null_nodes = 0
	total = get_number_of(gd, PROJECTS_COUNT_QUERY, {"org": org}, ["organization", "projectsV2"])
	lg.log_action("The organization has " + str(total) + " projects")
	for info in gd.download_paginated_object(PROJECTS_QUERY, {"org": org}, ["organization", "projectsV2"]):
		download_project(org, info)
	if gd.null_nodes > 0:
		sys.stdout.write("\nWarning: " + str(gd.null_nodes) + " projects of " + org + " were returned empty and were skipped. "
						"The token probably lacks the read:project scope (use a classic personal access token with read:project).\n")

if __name__ == "__main__":
	if len(sys.argv) <= 1:
		for organization in organizations:
			download_organization(organization)
	elif os.path.exists(sys.argv[1]):
		for organization in read_file_in_lines(sys.argv[1]):
			download_organization(organization)
	elif len(sys.argv) == 2 and "/" not in sys.argv[1]:
		download_organization(sys.argv[1])
	else:
		print_usage()
