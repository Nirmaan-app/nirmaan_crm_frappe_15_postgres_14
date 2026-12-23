app_name = "nirmaan_crm"
app_title = "Nirmaan CRM"
app_publisher = "Abhishek Kumar"
app_description = "Bare bones CRM for offline leads"
app_email = "abhishek@nirmaan.app"
app_license = "mit"
# required_apps = []

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/nirmaan_crm/css/nirmaan_crm.css"
# app_include_js = "/assets/nirmaan_crm/js/nirmaan_crm.js"

# include js, css files in header of web template
# web_include_css = "/assets/nirmaan_crm/css/nirmaan_crm.css"
# web_include_js = "/assets/nirmaan_crm/js/nirmaan_crm.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "nirmaan_crm/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "nirmaan_crm/public/icons.svg"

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
# 	"methods": "nirmaan_crm.utils.jinja_methods",
# 	"filters": "nirmaan_crm.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "nirmaan_crm.install.before_install"
# after_install = "nirmaan_crm.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "nirmaan_crm.uninstall.before_uninstall"
# after_uninstall = "nirmaan_crm.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "nirmaan_crm.utils.before_app_install"
# after_app_install = "nirmaan_crm.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "nirmaan_crm.utils.before_app_uninstall"
# after_app_uninstall = "nirmaan_crm.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "nirmaan_crm.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
permission_query_conditions = {
    # Companies (Customers rows) have no CRM visibility rule: every CRM person sees every company (decision 27).
    # "CRM Contacts": "nirmaan_crm.nirmaan_crm.permissions.get_contact_permission_query_conditions",
    "CRM Task": "nirmaan_crm.nirmaan_crm.permissions.get_task_permission_query_conditions",
    "CRM BOQ": "nirmaan_crm.nirmaan_crm.permissions.get_boq_permission_query_conditions",
}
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

# The CRM no longer hooks into logins, CRM Users deletes or User Permissions. On Stack's site these hooks would
# run for every Stack login: copy each one into the CRM's people table, delete a Stack login when a CRM member is
# deleted, and fail Stack's project assignment for anyone without a CRM record. People are created and updated
# by the CRM's own Add / Edit (people.py), and after the merge by Stack's Users screen.
doc_events = {
    "User": {
        # Adds the roles of the person's CRM profile after Frappe refills roles from the login's one profile.
        "validate": "nirmaan_crm.role_service.apply_crm_roles",
        # A renamed login keeps its CRM work: the CRM's plain-email person fields move to the new address (B10).
        "after_rename": "nirmaan_crm.people.on_login_rename",
    },
    # Stack's people table, on Stack's site only (plan step 2.4): a changed CRM Role reaches the login's roles.
    "Nirmaan Users": {
        "on_update": "nirmaan_crm.role_service.on_people_update",
    },
    # A CRM company is a row of Stack's Customers table since the company merge (decision 22). No validate hook: the
    # duplicate check is Stack's.
    "Customers": {
        "before_insert": "nirmaan_crm.integrations.controllers.company_salesperson.assign_creating_salesperson",
        "on_update": "nirmaan_crm.integrations.controllers.company_salesperson.hand_over_records_on_change",
    },
    "CRM Task": {
        "on_update": "nirmaan_crm.integrations.controllers.last_meeting_on.on_meeting_update",
    },
    "CRM Project Estimation": {
        "on_update": "nirmaan_crm.integrations.controllers.crm_project_estimation.on_estimation_update",
    },
}

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"nirmaan_crm.tasks.all"
# 	],
# 	"daily": [
# 		"nirmaan_crm.tasks.daily"
# 	],
# 	"hourly": [
# 		"nirmaan_crm.tasks.hourly"
# 	],
# 	"weekly": [
# 		"nirmaan_crm.tasks.weekly"
# 	],
# 	"monthly": [
# 		"nirmaan_crm.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "nirmaan_crm.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "nirmaan_crm.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "nirmaan_crm.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["nirmaan_crm.utils.before_request"]
# after_request = ["nirmaan_crm.utils.after_request"]

# Job Events
# ----------
# before_job = ["nirmaan_crm.utils.before_job"]
# after_job = ["nirmaan_crm.utils.after_job"]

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
# 	"nirmaan_crm.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# The CRM exports only its own roles and profiles, named exactly. Stack, on the same site after the merge,
# exports "Nirmaan ..." names; a "like" filter here would capture or overwrite Stack's roles.
# The two "Nirmaan Admin User ..." names stay until Admin moves to Stack's Admin profile.
CRM_ROLES = [
    "CRM Sales User",
    "CRM Sales User Profile",
    "CRM Estimations User",
    "CRM Estimations User Profile",
    "CRM Estimations Lead Profile",
    "Nirmaan Admin User",
    "Nirmaan Admin User Profile",
]
CRM_ROLE_PROFILES = [
    "CRM Sales User Profile",
    "CRM Estimations User Profile",
    "CRM Estimations Lead Profile",
    "Nirmaan Admin User Profile",
]

fixtures = [
    {"dt": "Role", "filters": [["name", "in", CRM_ROLES]]},
    {"dt": "Role Profile", "filters": [["name", "in", CRM_ROLE_PROFILES]]},
    {"dt": "Portal Menu Item", "filters": [["title", "=", "Nirmaan CRM"]]},
    "CRM Company Type",
]


website_route_rules = [{'from_route': '/crm/<path:app_path>', 'to_route': 'crm'},]