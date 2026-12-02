app_name = "erpcloud_elafauto"
app_title = "ERPCloud ElafAuto"
app_publisher = "Globcom Qatar"
app_description = "Enterprise Resource Planning ERPCloud Custom Development for ElafAuto Qatar"
app_email = "info@globcomqatar.com"
app_license = "mit"

# Apps
# ------------------

required_apps = ["erpnext"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "erpcloud_elafauto",
# 		"logo": "/assets/erpcloud_elafauto/logo.png",
# 		"title": "ERPCloud ElafAuto",
# 		"route": "/erpcloud_elafauto",
# 		"has_permission": "erpcloud_elafauto.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/erpcloud_elafauto/css/erpcloud_elafauto.css"
app_include_js = [
	"/assets/erpcloud_elafauto/js/vehicle_picker.js?v=15.1.0",
]

# include js, css files in header of web template
# web_include_css = "/assets/erpcloud_elafauto/css/erpcloud_elafauto.css"
# web_include_js = "/assets/erpcloud_elafauto/js/erpcloud_elafauto.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "erpcloud_elafauto/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"Item": "public/js/item.js",
	"Quotation": "public/js/quotation.js",
	"Sales Order": "public/js/sales_order.js",
	"Purchase Order": "public/js/purchase_order.js",
	"Purchase Receipt": "public/js/purchase_receipt.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "erpcloud_elafauto/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "erpcloud_elafauto.utils.jinja_methods",
# 	"filters": "erpcloud_elafauto.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "erpcloud_elafauto.install.before_install"
# after_install = "erpcloud_elafauto.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "erpcloud_elafauto.uninstall.before_uninstall"
# after_uninstall = "erpcloud_elafauto.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "erpcloud_elafauto.utils.before_app_install"
# after_app_install = "erpcloud_elafauto.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "erpcloud_elafauto.utils.before_app_uninstall"
# after_app_uninstall = "erpcloud_elafauto.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "erpcloud_elafauto.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"erpcloud_elafauto.tasks.all"
# 	],
# 	"daily": [
# 		"erpcloud_elafauto.tasks.daily"
# 	],
# 	"hourly": [
# 		"erpcloud_elafauto.tasks.hourly"
# 	],
# 	"weekly": [
# 		"erpcloud_elafauto.tasks.weekly"
# 	],
# 	"monthly": [
# 		"erpcloud_elafauto.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "erpcloud_elafauto.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "erpcloud_elafauto.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "erpcloud_elafauto.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["erpcloud_elafauto.utils.before_request"]
# after_request = ["erpcloud_elafauto.utils.after_request"]

# Job Events
# ----------
# before_job = ["erpcloud_elafauto.utils.before_job"]
# after_job = ["erpcloud_elafauto.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"erpcloud_elafauto.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

# ERPCloud ElafAuto 15.1.0 — vehicle masters, picker, Purchase Receipt vehicle IDs, Vehicle Price Breakdown
# ---------------------------------------------------------------------------
fixtures = [
	{"dt": "Custom Field", "filters": [["module", "=", "ERPCloud ElafAuto"]]},
	{"dt": "Property Setter", "filters": [["module", "=", "ERPCloud ElafAuto"]]},
]

doc_events = {
	"Item": {
		"before_naming": "erpcloud_elafauto.item_validation.before_naming",
		"before_validate": "erpcloud_elafauto.item_validation.before_validate",
	},
	"Serial No": {
		"validate": "erpcloud_elafauto.serial_no_validation.validate_unique_identifiers",
	},
	"Purchase Receipt": {
		"validate": "erpcloud_elafauto.purchase_receipt_vehicle_details.validate",
		"before_submit": "erpcloud_elafauto.purchase_receipt_vehicle_details.before_submit",
		"on_submit": "erpcloud_elafauto.purchase_receipt_vehicle_details.apply_vehicle_details_on_submit",
	},
}

override_doctype_dashboards = {
	"Brand": "erpcloud_elafauto.brand_dashboard.get_data",
	"Quotation": "erpcloud_elafauto.selling_dashboards.get_quotation_data",
	"Sales Order": "erpcloud_elafauto.selling_dashboards.get_sales_order_data",
}
