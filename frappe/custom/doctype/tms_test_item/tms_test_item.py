# Copyright (c) 2026, Frappe Technologies and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class TMSTestItem(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.custom.doctype.tms_test_tag.tms_test_tag import TMSTestTag
		from frappe.types import DF

		roles: DF.TableMultiSelect[TMSTestTag]
		title: DF.Data
	# end: auto-generated types

	pass
