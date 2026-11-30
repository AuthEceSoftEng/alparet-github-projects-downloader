import pymongo
from config import database_host_and_port, database_name

# Reports how the items of the projects connect to the issues and pull requests that were downloaded by the
# GitHub repos downloader (collections issues and pulls of the same database).
db = pymongo.MongoClient(database_host_and_port)[database_name]
print("projects: %d, items: %d (removed: %d)" % (db["projects"].estimated_document_count(), db["projectItems"].estimated_document_count(),
	db["projectItems"].count_documents({"removed": True})))
for item_type, collection in (("Issue", "issues"), ("PullRequest", "pulls")):
	pipeline = [
		{"$match": {"content.type": item_type, "removed": False}},
		{"$lookup": {"from": collection, "localField": "content.content_id", "foreignField": "_id", "as": "found"}},
		{"$group": {"_id": {"$gt": [{"$size": "$found"}, 0]}, "n": {"$sum": 1}}}]
	counts = {r["_id"]: r["n"] for r in db["projectItems"].aggregate(pipeline)}
	print("%s items: %d found in %s, %d not found" % (item_type, counts.get(True, 0), collection, counts.get(False, 0)))
	missing = db["projectItems"].aggregate([
		{"$match": {"content.type": item_type, "removed": False, "content.in_repo_dataset": False}},
		{"$group": {"_id": "$content.repo_name", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}, {"$limit": 10}])
	print("  top repos that are not in the repos collection:", [(r["_id"], r["n"]) for r in missing])
