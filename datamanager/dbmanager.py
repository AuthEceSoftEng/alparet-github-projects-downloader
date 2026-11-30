import os
from datamanager.filemanager import FileManager
from config import dataFolderPath, always_write_to_disk

class DBManager(FileManager):
	"""
	Class that implements a disk manager (the data are written as JSON files). To use this class, you must first call
	the method initialize_write_to_disk, then optionally call any other method for writing data to disk, and
	finally call the method finalize_write_to_disk.
	"""
	def __init__(self):
		"""
		Initializes this DB manager.
		"""
		self.create_folder_if_it_does_not_exist(dataFolderPath)

	def initialize_write_to_disk(self, project_key):
		"""
		Initializes the writing of a project to disk. Creates all the necessary directories.

		:param project_key: the key of the project (organization_number), which is also its folder.
		"""
		rootfolder = os.path.join(dataFolderPath, project_key)
		self.create_folder_if_it_does_not_exist(rootfolder)
		self.create_folder_if_it_does_not_exist(os.path.join(rootfolder, "fields"))
		self.create_folder_if_it_does_not_exist(os.path.join(rootfolder, "views"))
		self.create_folder_if_it_does_not_exist(os.path.join(rootfolder, "items"))
		self.create_folder_if_it_does_not_exist(os.path.join(rootfolder, "statusUpdates"))

	def project_exists(self, project_key):
		"""
		Check if a project exists in the disk. The existence of the project is determined by whether it has an info.json file.

		:param project_key: the key of the project.
		:returns: True if the project exists, or False otherwise.
		"""
		return os.path.exists(os.path.join(dataFolderPath, project_key, "info.json"))

	def project_crawl_complete(self, project_key):
		"""
		Checks whether the last crawl of a project was completed normally.

		:param project_key: the key of the project.
		:returns: True if the last crawl of the project was complete, or False otherwise.
		"""
		info = self.read_json_from_file_if_it_exists(os.path.join(dataFolderPath, project_key, "info.json"))
		return bool(info.get("lastcrawlcomplete", False))

	def finalize_write_to_disk(self, project_key, project, crawldatetime, lastcrawlcomplete):
		"""
		Finalizes the writing of a project to disk.

		:param project_key: the key of the project.
		:param project: the project data to be written to disk.
		:param crawldatetime: the time that this crawl started.
		:param lastcrawlcomplete: the status of the last crawl, either True for complete of False otherwise.
		"""
		rootfolder = os.path.join(dataFolderPath, project_key)
		if not always_write_to_disk and project.info_exists():
			self.write_json_to_file(os.path.join(rootfolder, "info.json"), project["info"])
			for kind in ("fields", "views", "items", "statusUpdates"):
				for element in project[kind].values():
					self.write_json_to_file(os.path.join(rootfolder, kind, element["id"] + ".json"), element)
		info = self.read_json_from_file_if_it_exists(os.path.join(rootfolder, "info.json"))
		if info:
			info["lastcrawlcomplete"] = lastcrawlcomplete
			info["lastcrawled"] = crawldatetime
			self.write_json_to_file(os.path.join(rootfolder, "info.json"), info)

	def write_project_info_to_disk(self, project_key, info):
		"""
		Writes the info of a project to disk.

		:param project_key: the key of the project.
		:param info: the info to be written to disk.
		"""
		if always_write_to_disk:
			self.write_json_to_file(os.path.join(dataFolderPath, project_key, "info.json"), info)

	def write_project_element_to_disk(self, project_key, kind, element):
		"""
		Writes an element (field, view, item or status update) of a project to disk.

		:param project_key: the key of the project.
		:param kind: the type of the element: fields, views, items or statusUpdates.
		:param element: the element to be written to disk.
		"""
		if always_write_to_disk:
			self.write_json_to_file(os.path.join(dataFolderPath, project_key, kind, element["id"] + ".json"), element)

	def write_project_field_to_disk(self, project_key, field):
		self.write_project_element_to_disk(project_key, "fields", field)

	def write_project_view_to_disk(self, project_key, view):
		self.write_project_element_to_disk(project_key, "views", view)

	def write_project_item_to_disk(self, project_key, item):
		self.write_project_element_to_disk(project_key, "items", item)

	def write_project_status_update_to_disk(self, project_key, status_update):
		self.write_project_element_to_disk(project_key, "statusUpdates", status_update)
