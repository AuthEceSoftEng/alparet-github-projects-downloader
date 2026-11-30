
class Project(dict):
	"""
	Class that includes the data of a GitHub project (v2). This class is implemented as a dict
	and includes also several helper functions for adding data.
	"""
	def __init__(self):
		"""
		Initializes this project with empty data.
		"""
		super().__init__()
		self["info"] = {}
		self["fields"] = {}
		self["views"] = {}
		self["items"] = {}
		self["statusUpdates"] = {}

	def info_exists(self):
		"""
		Checks if the info of the project exists.

		:returns: True if the project info exists, or False otherwise.
		"""
		return bool(self["info"])

	def add_info(self, info):
		"""
		Adds the info of the project.

		:param info: the info to be added to the project.
		"""
		self["info"] = info

	def add_field(self, field):
		"""
		Adds a field to the project.

		:param field: the field to be added to the project.
		"""
		self["fields"][field["id"]] = field

	def add_view(self, view):
		"""
		Adds a view to the project.

		:param view: the view to be added to the project.
		"""
		self["views"][view["id"]] = view

	def add_item(self, item):
		"""
		Adds an item to the project.

		:param item: the item to be added to the project.
		"""
		self["items"][item["id"]] = item

	def add_status_update(self, status_update):
		"""
		Adds a status update to the project.

		:param status_update: the status update to be added to the project.
		"""
		self["statusUpdates"][status_update["id"]] = status_update
