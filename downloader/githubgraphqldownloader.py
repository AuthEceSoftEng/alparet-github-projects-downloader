import sys
import time
import datetime
import requests
from urllib3.exceptions import TimeoutError

GRAPHQL_ADDRESS = "https://api.github.com/graphql"

class GithubGraphQLDownloader:
	"""
	Class that implements a downloader for the GitHub GraphQL API (the only API that provides GitHub Projects v2).
	"""
	def __init__(self, apikey):
		"""
		Initializes this GitHub GraphQL API Downloader.

		:param apikey: the GitHub api key.
		"""
		self.remaining_points = -1
		self.resettime = None
		self.credentials = apikey
		self.null_nodes = 0
		if not self.check_credentials():
			sys.stdout.write("Wrong Credentials!\n")
			exit()

	def set_rate_limit(self, rate_limit):
		"""
		Sets the current rate limit of the GitHub GraphQL API (points per hour). If the number of remaining
		points is less than 100, then this function keeps waiting until the allowed points are reset.

		:param rate_limit: the rateLimit object of a GraphQL response (with fields remaining and resetAt).
		"""
		if not rate_limit:
			return
		self.remaining_points = int(rate_limit["remaining"])
		self.resettime = datetime.datetime.fromisoformat(rate_limit["resetAt"].replace("Z", "+00:00"))
		if self.remaining_points < 100:
			sys.stdout.write('\nOops! You have exceeded the requests limit!\nYou have to wait until ' + self.resettime.astimezone().strftime('%H:%M') + '..\n')
			waitsecs = int((self.resettime - datetime.datetime.now(datetime.timezone.utc)).total_seconds()) + 60
			while waitsecs > 0:
				time.sleep(1)
				waitsecs -= 1
			self.remaining_points = 5000
			sys.stdout.write('\nDone!!')

	def check_credentials(self):
		"""
		Checks whether the credentials are correct.

		:returns: True if the credentials are correct, or False otherwise.
		"""
		try:
			r = requests.post(GRAPHQL_ADDRESS, json = {"query": "query { viewer { login } rateLimit { remaining resetAt } }"},
							headers = {'Authorization': 'bearer ' + self.credentials}, timeout = 60)
			if int(r.status_code) == 200 and "errors" not in r.json():
				self.set_rate_limit(r.json()["data"]["rateLimit"])
				return True
			else:
				return False
		except:
			return False

	def download_request(self, query, variables = None):
		"""
		Implements a download request.

		:param query: the GraphQL query.
		:param variables: the variables of the query, as a dict.
		:returns: the response of the request, or None if all attempts failed.
		"""
		for attempt in range(5):
			try:
				r = requests.post(GRAPHQL_ADDRESS, json = {"query": query, "variables": variables or {}},
								headers = {'Authorization': 'bearer ' + self.credentials}, timeout = 120)
				if r.status_code in (502, 503, 504):
					# transient server-side error: back off and retry (30s, 60s, 90s, ...)
					time.sleep(30 * (attempt + 1))
					continue
				if r.status_code in (403, 429):
					# secondary rate limit: honour the Retry-After header if present
					time.sleep(int(r.headers['retry-after']) + 5 if 'retry-after' in r.headers else 60 * (attempt + 1))
					continue
				return r
			except (TimeoutError, requests.exceptions.RequestException):
				# transient network error (timeout, dropped/incomplete response, ...): back off and retry
				time.sleep(30 * (attempt + 1))
		return None

	def download_object(self, query, variables = None):
		"""
		Downloads an object of the GitHub GraphQL API.

		:param query: the GraphQL query.
		:param variables: the variables of the query, as a dict.
		:returns: the data of the response of the request.
		"""
		r = self.download_request(query, variables)
		if r is None:
			raise RuntimeError("GitHub GraphQL request failed after retries")
		if r.status_code != 200:
			raise RuntimeError("GitHub GraphQL request failed: HTTP " + str(r.status_code) + " " + r.text[:300])
		content = r.json()
		data = content.get("data")
		if "errors" in content:
			if data is None or any(e.get("type") == "RATE_LIMITED" for e in content["errors"]):
				raise RuntimeError("GitHub GraphQL errors: " + str(content["errors"])[:500])
			sys.stdout.write("\nWarning: GraphQL errors: " + str(content["errors"])[:300] + "\n")
		if data and "rateLimit" in data:
			self.set_rate_limit(data["rateLimit"])
		return data

	def download_paginated_object(self, query, variables, connection_path):
		"""
		Downloads a paginated object (a GraphQL connection) of the GitHub GraphQL API, using cursors. The query
		must have a variable $cursor (String) and the connection must include nodes and pageInfo { hasNextPage endCursor }.
		Nodes that the token has no access to are returned by GitHub as null, they are skipped and counted in null_nodes.

		:param query: the GraphQL query.
		:param variables: the variables of the query (the cursor is added by this method), as a dict.
		:param connection_path: the keys leading to the connection in the data, e.g. ["organization", "projectsV2"].
		:returns: a generator containing all the nodes of the connection.
		"""
		variables = dict(variables or {})
		cursor = None
		while True:
			variables["cursor"] = cursor
			connection = self.download_object(query, variables)
			for key in connection_path:
				connection = connection.get(key) if connection else None
			if not connection:
				break
			for node in connection["nodes"]:
				if node is None:
					self.null_nodes += 1
				else:
					yield node
			if not connection["pageInfo"]["hasNextPage"]:
				break
			cursor = connection["pageInfo"]["endCursor"]
