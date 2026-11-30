import pymongo
from config import database_host_and_port, database_name

# Creates the indexes of the project collections (run once, after the first download)
client = pymongo.MongoClient(database_host_and_port)
db = client[database_name]
for collection in ("projects", "projectFields", "projectViews", "projectItems", "projectStatusUpdates"):
	db[collection].create_index("project_key")
db["projects"].create_index([("org", 1), ("number", 1)])
db["projectItems"].create_index([("content.repo_name", 1), ("content.number", 1)])
db["projectItems"].create_index("content.content_id")
db["projectItems"].create_index("type")
print("Indexes created in database " + database_name)
