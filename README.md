# alparet-github-projects-downloader

Downloads the GitHub Projects (v2) of the [apache organization](https://github.com/orgs/apache/projects): the info of each
project, its fields, views, items and status updates. Part of the ALPARET dataset (see [alparet](../alparet)). Projects v2
are only available through the [GitHub GraphQL API](https://docs.github.com/en/graphql), which is what this tool uses.

## Storage
The data go to the **same MongoDB database** as [alparet-github-repo-downloader](../alparet-github-repo-downloader)
(`alparet-github`), so they can be joined with issues and pull requests (repos are in the collection `repos`).

| Collection | One document per | Content |
|---|---|---|
| `projects` | project | title, description, readme, number, `org`, `project_key` (`org_number`, e.g. `apache_12`), dates, `lastcrawlcomplete`, `lastcrawled` |
| `projectFields` | project field | name, data type, options (e.g. the status values), iterations |
| `projectViews` | project view | name, layout, filter |
| `projectItems` | item (card) of a project | type, `fieldValues` (e.g. Status, Priority), dates, `isArchived`, `removed`, and `content` |
| `projectStatusUpdates` | status update of a project | body, status, dates |

All documents have `_id` equal to the GitHub node id, plus `project_id`, `project_key` and `org`.

Issues and pull requests are **not** duplicated: the `content` of such an item is only a reference
```
{ "type": "Issue" | "PullRequest", "repo_name": "apache_kafka", "number": 1234, "content_id": 98765432, "in_repo_dataset": true }
```
- `repo_name` is the `repo_name` of the repo collections (`owner_repo`).
- `content_id` is the `_id` of the document in `issues` / `pulls`, so an item joins to its issue with
  `projectItems.content.content_id = issues._id` (or `repo_name` + `number`).
- `in_repo_dataset` tells whether the repo exists in `repos` (items may refer to repos that are not downloaded).
- Draft issues exist only in the project, so their title and body are stored in `content`.
- Items that disappear from a project are kept and flagged `removed: true` after a complete crawl.

`python link_report.py` shows how many references are found in `issues` and `pulls`.

## Setup
- `pip install -r requirements.txt`
- Copy `.env.example` to `.env` and set `GITHUB_AUTH_TOKEN`: it must be a **classic** personal access token with the
  `read:project` scope (and `public_repo`); a token without it returns empty projects. `.env` is not meant to be shared or committed.

## Usage
```
python ghprojectsdownloader.py [organization_or_file_with_organizations]
python create_indexes.py        # once
```
Without an argument the organizations in `ORGANIZATIONS` are used. Projects are small, so every run re-reads each project
completely. With `UPDATE_EXISTING_PROJECTS=false`, completed projects are skipped and interrupted ones are resumed. The
process exits on its own when done.

## Settings (`.env`)
| Variable | Meaning |
|---|---|
| `GITHUB_AUTH_TOKEN` | classic token with `read:project` |
| `ORGANIZATIONS` | comma-separated organizations (default `apache`) |
| `UPDATE_EXISTING_PROJECTS` | `false` skips projects that were completely downloaded |
| `VERBOSE` | 0 none, 1 simple messages, 2 progress bars |
| `ALWAYS_WRITE_TO_DISK` | write while downloading (`true`) or after a project is fully downloaded (`false`) |
| `USE_DATABASE`, `DATA_FOLDER_PATH` | `mongo` (default) or `disk` (debugging only) and its folder |
| `DATABASE_HOST_AND_PORT`, `DATABASE_NAME`, `NUM_BULK_OPERATIONS` | MongoDB connection and bulk size |
| `DOWNLOAD_FIELDS`, `DOWNLOAD_VIEWS`, `DOWNLOAD_ITEMS`, `DOWNLOAD_STATUS_UPDATES` | what to download besides the project info |
