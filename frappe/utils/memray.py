# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: MIT. See LICENSE

import os
import threading
from datetime import datetime
from enum import Enum
from functools import wraps

import frappe
from frappe.recorder import RecorderConfig

try:
	import memray
except ImportError:
	memray = None


class MemrayModule(Enum):
	API = "api"
	DB = "db"
	WEB = "web"
	RPC = "rpc"
	WORKER = "worker"
	SCHEDULER = "scheduler"
	CLI = "cli"


_memray_lock = threading.Lock()


def _memray_enabled():
	if getattr(frappe.conf, "memray_profile", False):
		return True

	if RecorderConfig.retrieve() is not None:
		return RecorderConfig.retrieve().memray_profile

	return False


def _module_enabled(module: MemrayModule):
	enabled_modules = getattr(frappe.conf, "memray_modules", None)

	if not enabled_modules:
		return True

	return module.value in enabled_modules


def memray_profile(module: MemrayModule):
	def decorator(func):
		@wraps(func)
		def wrapper(*args, **kwargs):
			if not _memray_enabled():
				return func(*args, **kwargs)

			if memray is None:
				raise RuntimeError("memray profiling enabled but memray is not installed")

			if not _module_enabled(module):
				return func(*args, **kwargs)

			filename = f"memray-{module.value}-{datetime.now():%Y%m%d-%H%M%S-%f}-{os.getpid()}.bin"
			path = frappe.get_site_path("profiler", "memray", filename)

			os.makedirs(os.path.dirname(path), exist_ok=True)

			if not _memray_lock.acquire(blocking=False):
				return func(*args, **kwargs)

			try:
				with memray.Tracker(
					destination=memray.FileDestination(path, overwrite=True),
					follow_fork=True,
				):
					frappe.logger().info("Memray profiling active: %s", path)
					return func(*args, **kwargs)
			finally:
				_memray_lock.release()

		return wrapper

	return decorator
