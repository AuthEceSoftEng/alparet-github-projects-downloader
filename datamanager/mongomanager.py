import pymongo
from datamanager.databasemanager import DatabaseManager
from config import always_write_to_disk, database_host_and_port, database_name

class MongoDBManager(DatabaseManager):
	"""
	Class that implements a MongoDB manager. The collections are stored in the same database as the GitHub repos
	(see the GitHub repos downloader), so that the items of the projects can be joined to the issues and pull requests.
	To use this class, you must first call the method initialize_write_to_disk, then optionally call any other method for
	writing data to disk, and finally call the method finalize_write_to_disk.
	"""
	def __init__(self):
		"""
		Initializes this DB manager.
		"""
		self.client = pymongo.MongoClient(database_host_and_port)
		self.db = self.client[database_name]
		self.projects = self.db["projects"]
		self.projectFields = self.db["projectFields"]
		self.projectViews = self.db["projectViews"]
		self.projectItems = self.db["projectItems"]
		self.projectStatusUpdates = self.db["projectStatusUpdates"]
		self.repos = self.db["repos"]  # the repos of the GitHub repos downloader (read-only, for flagging items)
		self.known_repos = set()

	def initialize_write_to_disk(self, project_key):
		"""
		Initializes the writing of a project to disk. In the case of MongoDB nothing needs to be done.

		:param project_key: the key of the project (organization_number).
		"""
		pass

	def project_exists(self, project_key):
		"""
		Check if a project exists in the database.

		:param project_key: the key of the project.
		:returns: True if the project exists, or False otherwise.
		"""
		return self.projects.find_one({"project_key": project_key}) is not None

	def project_crawl_complete(self, project_key):
		"""
		Checks whether the last crawl of a project was completed normally.

		:param project_key: the key of the project.
		:returns: True if the last crawl of the project was complete, or False otherwise.
		"""
		info = self.projects.find_one({"project_key": project_key}, {"lastcrawlcomplete": 1})
		return bool(info) and bool(info.get("lastcrawlcomplete", False))

	def flag_item(self, item):
		"""
		Flags an item that refers to an issue or a pull request with in_repo_dataset (True if the repo of the issue
		or pull request exists in the repos collection of this database, or False otherwise).

		:param item: the item to be flagged.
		"""
		content = item.get("content")
		if content and "repo_name" in content:
			repo_name = content["repo_name"]
			if repo_name not in self.known_repos and self.repos.find_one({"repo_name": repo_name}, {"_id": 1}) is not None:
				self.known_repos.add(repo_name)
			content["in_repo_dataset"] = repo_name in self.known_repos

	def finalize_write_to_disk(self, project_key, project, crawldatetime, lastcrawlcomplete):
		"""
		Finalizes the writing of a project to the database.

		:param project_key: the key of the project.
		:param project: the project data to be written to the database.
		:param crawldatetime: the time that this crawl started.
		:param lastcrawlcomplete: the status of the last crawl, either True for complete of False otherwise.
		"""
		if not always_write_to_disk and project.info_exists():
			project["info"]["_id"] = project["info"]["id"]
			self.projects.update_one({"_id": project["info"]["_id"]}, {"$set": project["info"]}, upsert = True)
			for kind, collection in (("fields", self.projectFields), ("views", self.projectViews),
									("items", self.projectItems), ("statusUpdates", self.projectStatusUpdates)):
				for element in project[kind].values():
					element["_id"] = element["id"]
					if kind == "items":
						self.flag_item(element)
				self.update_multiple(collection, project[kind].values(), upsert = True)
		if project.info_exists():
			# Record the outcome of this crawl (only the two crawl-status fields are touched)
			self.projects.update_one({"_id": project["info"]["id"]}, {"$set": {"lastcrawlcomplete": lastcrawlcomplete, "lastcrawled": crawldatetime}}, upsert = True)
			if lastcrawlcomplete:
				# items that were not seen in this (complete) crawl have been removed from the project
				self.projectItems.update_many({"project_key": project_key, "lastseen": {"$lt": crawldatetime}}, {"$set": {"removed": True}})

	def write_project_info_to_disk(self, project_key, info):
		"""
		Writes the info of a project to the database.

		:param project_key: the key of the project.
		:param info: the info to be written to the database.
		"""
		if always_write_to_disk:
			info["_id"] = info["id"]
			self.projects.update_one({"_id": info["_id"]}, {"$set": info}, upsert = True)

	def write_project_field_to_disk(self, project_key, field):
		"""
		Writes a field of a project to the database.

		:param project_key: the key of the project.
		:param field: the field to be written to the database.
		"""
		if always_write_to_disk:
			field["_id"] = field["id"]
			self.projectFields.update_one({"_id": field["_id"]}, {"$set": field}, upsert = True)

	def write_project_view_to_disk(self, project_key, view):
		"""
		Writes a view of a project to the database.

		:param project_key: the key of the project.
		:param view: the view to be written to the database.
		"""
		if always_write_to_disk:
			view["_id"] = view["id"]
			self.projectViews.update_one({"_id": view["_id"]}, {"$set": view}, upsert = True)

	def write_project_item_to_disk(self, project_key, item):
		"""
		Writes an item of a project to the database.

		:param project_key: the key of the project.
		:param item: the item to be written to the database.
		"""
		if always_write_to_disk:
			item["_id"] = item["id"]
			self.flag_item(item)
			self.projectItems.update_one({"_id": item["_id"]}, {"$set": item}, upsert = True)

	def write_project_status_update_to_disk(self, project_key, status_update):
		"""
		Writes a status update of a project to the database.

		:param project_key: the key of the project.
		:param status_update: the status update to be written to the database.
		"""
		if always_write_to_disk:
			status_update["_id"] = status_update["id"]
			self.projectStatusUpdates.update_one({"_id": status_update["_id"]}, {"$set": status_update}, upsert = True)
