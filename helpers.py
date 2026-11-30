def get_number_of(gdownloader, query, variables, path):
	"""
	Posts a request using an instance of GithubGraphQLDownloader and returns the number (totalCount)
	of the elements of a connection (e.g. number of items of a project).

	:param gdownloader: an instance of GithubGraphQLDownloader.
	:param query: the GraphQL query that includes the connection with the totalCount field.
	:param variables: the variables of the query.
	:param path: the keys leading to the connection in the data, e.g. ["node", "items"].
	:returns: the totalCount of the connection, or None if it cannot be determined.
	"""
	data = gdownloader.download_object(query, variables)
	for key in path:
		data = data.get(key) if data else None
	return data["totalCount"] if data else None

def parse_field_values(nodes):
	"""
	Converts the field values of a project item to a dict with the name of each field as key.

	:param nodes: the nodes of the fieldValues connection of an item.
	:returns: a dict from field names to values (text, number, date, option name, iteration title, list of
	          label names, list of user logins, milestone, or repository name).
	"""
	values = {}
	for node in nodes:
		if not node or not node.get("field") or not node["field"].get("name"):
			continue
		kind = node["__typename"]
		if kind == "ProjectV2ItemFieldTextValue":
			value = node["text"]
		elif kind == "ProjectV2ItemFieldNumberValue":
			value = node["number"]
		elif kind == "ProjectV2ItemFieldDateValue":
			value = node["date"]
		elif kind == "ProjectV2ItemFieldSingleSelectValue":
			value = node["name"]
		elif kind == "ProjectV2ItemFieldIterationValue":
			value = node["title"]
		elif kind == "ProjectV2ItemFieldLabelValue":
			value = [label["name"] for label in node["labels"]["nodes"] if label]
		elif kind == "ProjectV2ItemFieldUserValue":
			value = [user["login"] for user in node["users"]["nodes"] if user]
		elif kind == "ProjectV2ItemFieldMilestoneValue":
			value = {"number": node["milestone"]["number"], "title": node["milestone"]["title"]} if node["milestone"] else None
		elif kind == "ProjectV2ItemFieldRepositoryValue":
			value = node["repository"]["nameWithOwner"] if node["repository"] else None
		else:
			continue
		values[node["field"]["name"]] = value
	return values

def parse_content(content):
	"""
	Converts the content of a project item to a reference to the issue or pull request (the data of issues and pull
	requests are not stored here, they are stored in the GitHub repos collections), or to the full data of a draft issue.

	:param content: the content of a project item.
	:returns: for issues and pull requests a dict with type, repo_name (same as in the repos collection, i.e. owner_repo),
	          number and content_id (the id of the issue/pull request, which is the _id of its document in the repos
	          collections); for draft issues a dict with the title and body; or None for redacted items.
	"""
	if not content:
		return None
	kind = content["__typename"]
	if kind in ("Issue", "PullRequest"):
		return {"type": kind, "repo_name": content["repository"]["nameWithOwner"].replace("/", "_"),
				"number": content["number"], "content_id": content["databaseId"]}
	if kind == "DraftIssue":
		return {"type": kind, "draft_id": content["id"], "title": content["title"], "body": content["body"],
				"creator": content["creator"]["login"] if content["creator"] else None,
				"createdAt": content["createdAt"], "updatedAt": content["updatedAt"]}
	return None

def parse_item(item):
	"""
	Converts an item of a project, as returned by the GraphQL API, to the document that is stored.

	:param item: the item as returned by the GraphQL API.
	:returns: the item with its content converted to a reference (or a draft issue) and its field values as a dict.
	"""
	item = dict(item)
	item["content"] = parse_content(item.get("content"))
	item["fieldValues"] = parse_field_values(item["fieldValues"]["nodes"]) if item.get("fieldValues") else {}
	return item

def read_file_in_lines(filename):
	"""
	Reads a file into lines.

	:param filename: the filename of the file to be read.
	:returns: a list with the lines of the file.
	"""
	with open(filename) as infile:
		lines = infile.readlines()
	return [line.strip() for line in lines if line.strip()]

def print_usage():
	"""
	Prints the usage information of this python file.
	"""
	print("Usage: python ghprojectsdownloader.py [arg]")
	print("where arg can be one of the following:")
	print("   (nothing) to download the projects of the organizations set in .env (ORGANIZATIONS)")
	print("   an organization login (e.g. apache)")
	print("   path to txt file containing organization logins, one per line")
