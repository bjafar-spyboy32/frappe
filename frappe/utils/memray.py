# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: MIT. See LICENSE

import os
import threading
from datetime import datetime
from enum import Enum
from functools import wraps

import frappe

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


def enable_memray_trace(module: MemrayModule):
	def decorator(func):
		@wraps(func)
		def wrapper(*args, **kwargs):
			global _memray_active

			if not getattr(frappe.conf, "enable_memray", False):
				return func(*args, **kwargs)

			if memray is None:
				raise RuntimeError("enable_memray is true but memray is not installed")

			if not getattr(frappe.conf, "memray_modules", False):
				return func(*args, **kwargs)

			enabled_modules = frappe.conf.memray_modules
			enabled_modules = {MemrayModule(m) for m in enabled_modules}

			if module not in enabled_modules:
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
