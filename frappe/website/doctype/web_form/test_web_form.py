# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: MIT. See LICENSE
import json
import re

import frappe
from frappe.core.doctype.doctype.test_doctype import new_doctype
from frappe.tests import IntegrationTestCase
from frappe.utils import set_request
from frappe.website.doctype.web_form.web_form import accept, process_table_multiselect_field
from frappe.website.serve import get_response_content

EXTRA_TEST_RECORD_DEPENDENCIES = ["Web Form"]

_TMS_CHILD_DOCTYPE = "Test Web Form TMS Member"
_TMS_PARENT_DOCTYPE = "Test Web Form TMS Item"
_TMS_WEB_FORM = "test-web-form-tms"


def _make_tms_doctypes():
	new_doctype(
		_TMS_CHILD_DOCTYPE,
		fields=[{"fieldname": "role", "fieldtype": "Link", "label": "Role", "options": "Role"}],
		custom=False,
		istable=1,
	).insert(ignore_if_duplicate=True)

	new_doctype(
		_TMS_PARENT_DOCTYPE,
		fields=[
			{"fieldname": "title", "fieldtype": "Data", "label": "Title", "reqd": 1},
			{
				"fieldname": "members",
				"fieldtype": "Table MultiSelect",
				"label": "Members",
				"options": _TMS_CHILD_DOCTYPE,
			},
		],
		custom=False,
		autoname="field:title",
		naming_rule="By fieldname",
	).insert(ignore_if_duplicate=True)

	frappe.db.add_index(_TMS_PARENT_DOCTYPE, ["title"])
	frappe.db.commit()


def _make_tms_web_form():
	if frappe.db.exists("Web Form", _TMS_WEB_FORM):
		return
	frappe.get_doc(
		{
			"doctype": "Web Form",
			"name": _TMS_WEB_FORM,
			"title": "Test Web Form TMS",
			"page_name": _TMS_WEB_FORM,
			"doc_type": _TMS_PARENT_DOCTYPE,
			"published": 1,
			"login_required": 0,
			"allow_multiple": 1,
			"web_form_fields": [
				{
					"doctype": "Web Form Field",
					"fieldname": "title",
					"fieldtype": "Data",
					"label": "Title",
					"reqd": 1,
				},
				{
					"doctype": "Web Form Field",
					"fieldname": "members",
					"fieldtype": "Table MultiSelect",
					"label": "Members",
					"options": _TMS_CHILD_DOCTYPE,
				},
			],
		}
	).insert(ignore_permissions=True)
	frappe.db.commit()


def _cleanup_tms_fixtures():
	frappe.db.delete("Web Form Field", {"parent": _TMS_WEB_FORM})
	frappe.db.delete("Web Form", {"name": _TMS_WEB_FORM})
	frappe.db.delete(_TMS_PARENT_DOCTYPE, {"title": ("like", "_Test TMS%")})
	frappe.db.commit()

	for dt in (_TMS_PARENT_DOCTYPE, _TMS_CHILD_DOCTYPE):
		if frappe.db.exists("DocType", dt):
			frappe.delete_doc("DocType", dt, ignore_permissions=True)
	frappe.db.commit()


class TestWebForm(IntegrationTestCase):
	def setUp(self):
		frappe.conf.disable_website_cache = True

	def tearDown(self):
		frappe.conf.disable_website_cache = False

	def test_accept(self):
		frappe.set_user("Administrator")

		doc = {
			"doctype": "Event",
			"subject": "_Test Event Web Form",
			"description": "_Test Event Description",
			"starts_on": "2014-09-09",
		}

		accept(web_form="manage-events", data=json.dumps(doc))

		self.event_name = frappe.db.get_value("Event", {"subject": "_Test Event Web Form"})
		self.assertTrue(self.event_name)

	def test_edit(self):
		self.test_accept()

		doc = {
			"doctype": "Event",
			"subject": "_Test Event Web Form",
			"description": "_Test Event Description 1",
			"starts_on": "2014-09-09",
			"name": self.event_name,
		}

		self.assertNotEqual(
			frappe.db.get_value("Event", self.event_name, "description"), doc.get("description")
		)

		accept("manage-events", json.dumps(doc))

		self.assertEqual(frappe.db.get_value("Event", self.event_name, "description"), doc.get("description"))

	def test_webform_render(self):
		set_request(method="GET", path="manage-events/new")
		content = get_response_content("manage-events/new")
		self.assertIn('<h1 class="ellipsis">New Manage Events</h1>', content)
		self.assertIn('data-doctype="Web Form"', content)
		self.assertIn('data-path="manage-events/new"', content)
		self.assertIn('source-type="Generator"', content)

	def test_webform_html_meta_is_added(self):
		set_request(method="GET", path="manage-events/new")
		content = self.normalize_html(get_response_content("manage-events/new"))

		self.assertIn(self.normalize_html('<meta name="title" content="Test Meta Form Title">'), content)
		self.assertIn(
			self.normalize_html('<meta property="og:title" content="Test Meta Form Title">'), content
		)
		self.assertIn(
			self.normalize_html('<meta property="og:description" content="Test Meta Form Description">'),
			content,
		)
		self.assertIn(
			self.normalize_html('<meta property="og:image" content="https://frappe.io/files/frappe.png">'),
			content,
		)


class TestWebFormTableMultiSelect(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		_make_tms_doctypes()
		_make_tms_web_form()

	@classmethod
	def tearDownClass(cls):
		_cleanup_tms_fixtures()
		super().tearDownClass()

	def setUp(self):
		frappe.conf.disable_website_cache = True
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.conf.disable_website_cache = False

	def _unique_title(self, base):
		return f"{base} {frappe.generate_hash(length=6)}"

	def _get_allowed_role(self):
		return frappe.db.get_value("Role", {"name": ("!=", "All")}, "name")

	def test_process_table_multiselect_field_populates_link_options_and_fields(self):
		"""process_table_multiselect_field sets link_options and child link field metadata."""
		wf_field = frappe._dict(
			fieldtype="Table MultiSelect",
			fieldname="members",
			options=_TMS_CHILD_DOCTYPE,
			label="Members",
		)
		process_table_multiselect_field(wf_field, _TMS_WEB_FORM)

		self.assertIsInstance(wf_field.link_options, list)
		self.assertIsInstance(wf_field.fields, list)
		link_df = next((f for f in wf_field.fields if f.get("fieldtype") == "Link"), None)
		self.assertIsNotNone(link_df)
		self.assertEqual(link_df.get("options"), "Role")

	def test_rendered_page_includes_link_options_and_fields(self):
		"""Rendered web form page embeds link_options and fields for Table MultiSelect in frappe.web_form_doc."""
		set_request(method="GET", path=f"{_TMS_WEB_FORM}/new")
		content = get_response_content(f"{_TMS_WEB_FORM}/new")

		m = re.search(r"frappe\.web_form_doc\s*=\s*(\{.*?\});", content, re.DOTALL)
		self.assertIsNotNone(m, "frappe.web_form_doc not found in rendered page")

		doc = json.loads(m.group(1))
		tms_field = next(
			(f for f in doc.get("web_form_fields", []) if f.get("fieldtype") == "Table MultiSelect"),
			None,
		)
		self.assertIsNotNone(tms_field, "Table MultiSelect field missing from web_form_doc")
		self.assertIsInstance(tms_field.get("link_options"), list)
		self.assertIsInstance(tms_field.get("fields"), list)

	def test_accept_stores_child_rows(self):
		"""Valid Table MultiSelect submission inserts child rows on the document."""
		role = self._get_allowed_role()
		if not role:
			self.skipTest("No Role records available for test")

		title = self._unique_title("_Test TMS Valid")
		data = {"title": title, "members": [{"role": role}]}
		accept(web_form=_TMS_WEB_FORM, data=json.dumps(data))

		doc_name = frappe.db.get_value(_TMS_PARENT_DOCTYPE, {"title": title}, "name")
		self.assertTrue(doc_name)
		rows = frappe.get_all(_TMS_CHILD_DOCTYPE, filters={"parent": doc_name}, fields=["role"])
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0]["role"], role)

	def test_accept_rejects_tampered_value(self):
		"""Out-of-allowlist Table MultiSelect value raises PermissionError."""
		data = {
			"title": self._unique_title("_Test TMS Tamper"),
			"members": [{"role": "__nonexistent_role__"}],
		}
		with self.assertRaises(frappe.PermissionError):
			accept(web_form=_TMS_WEB_FORM, data=json.dumps(data))

	def test_accept_with_empty_table_multiselect(self):
		"""Submitting with no Table MultiSelect values inserts doc with no child rows."""
		title = self._unique_title("_Test TMS Empty")
		data = {"title": title}
		accept(web_form=_TMS_WEB_FORM, data=json.dumps(data))

		doc_name = frappe.db.get_value(_TMS_PARENT_DOCTYPE, {"title": title}, "name")
		self.assertTrue(doc_name)
		rows = frappe.get_all(_TMS_CHILD_DOCTYPE, filters={"parent": doc_name}, fields=["role"])
		self.assertEqual(rows, [])
