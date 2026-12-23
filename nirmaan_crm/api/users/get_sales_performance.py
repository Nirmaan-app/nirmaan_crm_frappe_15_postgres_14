import frappe
from nirmaan_crm.companies import COMPANY_DOCTYPE, COMPANY_NAME_FIELD
from frappe.utils import nowdate, getdate, add_days
from nirmaan_crm.people import ROLE_FIELD, list_crm_people

@frappe.whitelist(allow_guest=False)
def get_sales_performance_metrics():
    """
    Fetches sales performance metrics for sales users with 'CRM Sales User Profile' role.
    Includes:
    - IPM (In Person Meeting) & UMC (Unique Company Meetings) lists for 3 periods.
    - BOQR (BOQ Received) lists for 3 periods.
    - TAC (Total Assigned Companies - Cumulative CREATED) lists for 3 periods.
    """
    try:
        print("--- Starting get_sales_performance_metrics ---")

        # Get all active sales users with 'CRM Sales User Profile'
        sales_users = list_crm_people(
            filters={ROLE_FIELD: "CRM Sales User Profile"},
            fields=["name", "full_name", "email"]
        )

        if not sales_users:
            print("No sales users with 'CRM Sales User Profile' found.")
            return {"message": []} 

        performance_data = []

        # Define date ranges
        today = getdate(nowdate())
        this_week_start = add_days(today, -today.weekday())
        this_week_end = add_days(this_week_start, 6)
        last_week_end = add_days(this_week_start, -1)
        last_week_start = add_days(last_week_end, -6)
        last_30_days_start = add_days(today, -29)
        last_30_days_end = today

        print(f"TodayFCD: {today} -{last_30_days_end}")
        
        this_week_date_from_str = this_week_start
        this_week_date_to_str = this_week_end
        last_week_date_from_str = last_week_start
        last_week_date_to_str = last_week_end
        last_30_days_date_from_str = last_30_days_start
        last_30_days_date_to_str = last_30_days_end

        print(f"Today: {today}")
        print(f"This Week: {this_week_start} to {this_week_end}")
        print(f"Last Week: {last_week_start} to {last_week_end}")
        print(f"Last 30 Days: {last_30_days_start} to {last_30_days_end}")

        # Helper function to add date_from/date_to to each item dictionary
        # Modifying to accept optional date_from (for TAC)
        def add_date_range_to_items(items, date_from, date_to):
            modified_items = []
            for item in items:
                modified_item = item.copy() 
                if date_from: # Only add date_from if provided
                    modified_item["date_from"] = date_from
                modified_item["date_to"] = date_to
                modified_items.append(modified_item)
            return modified_items

        for user in sales_users:
            user_name = user.name
            user_full_name = user.full_name
            user_email = user.email
            print(f"\nProcessing sales user: {user_full_name} ({user_name}), Email: {user_email}")

            user_metrics = {
                "user_name": user_name,
                "full_name": user_full_name,
                "email": user_email,
                "IPM_this_week": [],
                "IPM_last_week": [],
                "IPM_last_30_days": [],
                "UMC_this_week": [],    # Unique Meeting Tasks per Company
                "UMC_last_week": [],    # Unique Meeting Tasks per Company
                "UMC_last_30_days": [], # Unique Meeting Tasks per Company
                # --- NEW TAC METRICS ---
                "TAC_this_week": [],    # Total Assigned Companies CREATED up to end of this week (Active/Non-Hold)
                "TAC_last_week": [],    # Total Assigned Companies CREATED up to end of last week (Active/Non-Hold)
                "TAC_last_30_days": [], # Total Assigned Companies CREATED up to end of last 30 days (Active/Non-Hold)
                # --- END NEW TAC METRICS ---
                "BOQR_this_week": [],
                "BOQR_last_week": [],
                "BOQR_last_30_days": [],
            }

            # --- Fields to fetch for CRM Task ---
            common_task_fields = [
                "name", "task_profile", "status", "type", "start_date",
                "company", f"company.{COMPANY_NAME_FIELD}", "company.priority", "company.last_meeting",
                "contact", "contact.first_name", "contact.last_name",
                "boq", "remarks"
            ]

            # --- IPM and UMC: This Week (Now Unique Per Company) ---
            this_week_meetings_raw = frappe.get_list(
                "CRM Task",
                filters=[
                    ["status", "=", "Completed"],
                    ["start_date", ">=", this_week_start],
                    ["start_date", "<=", this_week_end],
                    ["type", "=", "In Person Meeting"],
                    ["assigned_sales", "=", user_email],
                    ["company", "is", "set"] # Filter by assigned_sales & ensure Company is linked
                ],
                order_by="start_date desc",
                fields=common_task_fields,
            )
            # IPM retains both date_from and date_to
            user_metrics["IPM_this_week"] = add_date_range_to_items(this_week_meetings_raw, this_week_date_from_str, this_week_date_to_str)
            
            # Prepare Unique Meeting Tasks (UMC) for this week - UNIQUE PER COMPANY
            unique_companies_this_week = set()
            umc_tasks_this_week = []
            for meeting in user_metrics["IPM_this_week"]:
                company_id = meeting.get("company")
                if company_id and company_id not in unique_companies_this_week:
                    unique_companies_this_week.add(company_id)
                    umc_tasks_this_week.append(meeting)
            user_metrics["UMC_this_week"] = umc_tasks_this_week

            print(f"  This Week In Person Meetings: {len(this_week_meetings_raw)} (UMC - Unique Company: {len(user_metrics['UMC_this_week'])})")

            # --- IPM and UMC: Last Week (Now Unique Per Company) ---
            last_week_meetings_raw = frappe.get_list(
                "CRM Task",
                filters=[
                    ["status", "=", "Completed"],
                    ["start_date", ">=", last_week_start],
                    ["start_date", "<=", last_week_end],
                    ["type", "=", "In Person Meeting"],
                    ["assigned_sales", "=", user_email],
                    ["company", "is", "set"]
                ],
                order_by="start_date desc",
                fields=common_task_fields,
            )
            # IPM retains both date_from and date_to
            user_metrics["IPM_last_week"] = add_date_range_to_items(last_week_meetings_raw, last_week_date_from_str, last_week_date_to_str)
            
            unique_companies_last_week = set()
            umc_tasks_last_week = []
            for meeting in user_metrics["IPM_last_week"]:
                company_id = meeting.get("company")
                if company_id and company_id not in unique_companies_last_week:
                    unique_companies_last_week.add(company_id)
                    umc_tasks_last_week.append(meeting)
            user_metrics["UMC_last_week"] = umc_tasks_last_week
            
            print(f"  Last Week In Person Meetings: {len(last_week_meetings_raw)} (UMC - Unique Company: {len(user_metrics['UMC_last_week'])})")

            # --- IPM and UMC: Last 30 Days (Now Unique Per Company) ---
            last_30_days_meetings_raw = frappe.get_list(
                "CRM Task",
                filters=[
                    ["status", "=", "Completed"],
                    ["start_date", ">=", last_30_days_start],
                    ["start_date", "<=", last_30_days_end],
                    ["type", "=", "In Person Meeting"],
                    ["assigned_sales", "=", user_email],
                    ["company", "is", "set"]
                ],
                order_by="start_date desc",
                fields=common_task_fields,
            )
            # IPM retains both date_from and date_to
            user_metrics["IPM_last_30_days"] = add_date_range_to_items(last_30_days_meetings_raw, last_30_days_date_from_str, last_30_days_date_to_str)
            
            unique_companies_last_30_days = set()
            umc_tasks_last_30_days = []
            for meeting in user_metrics["IPM_last_30_days"]:
                company_id = meeting.get("company")
                if company_id and company_id not in unique_companies_last_30_days:
                    unique_companies_last_30_days.add(company_id)
                    umc_tasks_last_30_days.append(meeting)
            user_metrics["UMC_last_30_days"] = umc_tasks_last_30_days
            
            print(f"  Last 30 Days In Person Meetings: {len(last_30_days_meetings_raw)} (UMC - Unique Company: {len(user_metrics['UMC_last_30_days'])})")


            # =========================================================
            #             *** NEW TAC (CUMULATIVE) METRICS ***
            # =========================================================
            common_company_fields = ["name", COMPANY_NAME_FIELD, "priority", "last_meeting", "assigned_sales", "creation"]
            
            # Helper for fetching TAC (Cumulative Active Assigned Companies up to end_date)
            def fetch_cumulative_tac(end_date):
                next_day_start = add_days(getdate(end_date), 1) 

                companies = frappe.get_list(
                    COMPANY_DOCTYPE,
                    filters=[
                        ["assigned_sales", "=", user_email],
                        ["priority", "not in", ["Hold",""]], # Active/Non-Hold
                        # Only filter by <= end_date for cumulative total
                        ["creation", "<=", next_day_start], 
                    ],
                    fields=common_company_fields,
                    order_by="creation desc"
                )
                return companies

            # 1. TAC: This Week (Cumulative up to Sunday)
            this_week_tac_raw = fetch_cumulative_tac(this_week_end)
            # date_from is passed as None/Falsy so it is skipped by add_date_range_to_items
            user_metrics["TAC_this_week"] = add_date_range_to_items(this_week_tac_raw, None, this_week_date_to_str) 
            print(f"  TAC This Week (Cumulative): {len(this_week_tac_raw)} documents")

            # 2. TAC: Last Week (Cumulative up to previous Sunday)
            last_week_tac_raw = fetch_cumulative_tac(last_week_end)
            # date_from is passed as None/Falsy so it is skipped by add_date_range_to_items
            user_metrics["TAC_last_week"] = add_date_range_to_items(last_week_tac_raw, None, last_week_date_to_str)
            print(f"  TAC Last Week (Cumulative): {len(last_week_tac_raw)} documents")

            # 3. TAC: Last 30 Days (Cumulative up to Today)
            last_30_days_tac_raw = fetch_cumulative_tac(last_30_days_end)
            # date_from is passed as None/Falsy so it is skipped by add_date_range_to_items
            user_metrics["TAC_last_30_days"] = add_date_range_to_items(last_30_days_tac_raw, None, last_30_days_date_to_str)
            print(f"  TAC Last 30 Days (Cumulative): {len(last_30_days_tac_raw)} documents - {last_30_days_end}")
            # =========================================================
            #                  *** END NEW TAC METRICS ***
            # =========================================================

            # --- Fields to fetch for CRM BOQ ---
            common_boq_fields = [
                "name", "boq_name", "creation", "company", "boq_status",
            ]

            # BOQR: This Week
            this_week_boq_end_limit = add_days(this_week_end, 1)

            this_week_boqs = frappe.get_list(
                "CRM BOQ",
                filters=[
                    ["creation", ">=", this_week_start],
                    ["creation", "<=", this_week_boq_end_limit],
                    ["assigned_sales", "=", user_email]
                ],
                order_by="creation desc",
                fields=common_boq_fields,
            )
            # BOQR retains both date_from and date_to
            user_metrics["BOQR_this_week"] = add_date_range_to_items(this_week_boqs, this_week_date_from_str, this_week_date_to_str)
            print(f"  This Week BOQ Received: {len(this_week_boqs)} documents")

            # BOQR: Last Week
            last_week_boq_end_limit = add_days(last_week_end, 1)
            last_week_boqs = frappe.get_list(
                "CRM BOQ",
                filters=[
                    ["creation", ">=", last_week_start],
                    ["creation", "<=", last_week_boq_end_limit],
                    ["assigned_sales", "=", user_email]
                ],
                order_by="creation desc",
                fields=common_boq_fields,
            )
            # BOQR retains both date_from and date_to
            user_metrics["BOQR_last_week"] = add_date_range_to_items(last_week_boqs, last_week_date_from_str, last_week_date_to_str)
            print(f"  Last Week BOQ Received: {len(last_week_boqs)} documents")

            # BOQR: Last 30 Days
            last_30_days_boq_end_limit = add_days(last_30_days_end, 1)
            last_30_days_boqs = frappe.get_list(
                "CRM BOQ",
                filters=[
                    ["creation", ">=", last_30_days_start],
                    ["creation", "<=", last_30_days_boq_end_limit],
                    ["assigned_sales", "=", user_email]
                ],
                order_by="creation desc",
                fields=common_boq_fields,
            )
            # BOQR retains both date_from and date_to
            user_metrics["BOQR_last_30_days"] = add_date_range_to_items(last_30_days_boqs, last_30_days_date_from_str, last_30_days_date_to_str)
            print(f"  Last 30 Days BOQ Received: {len(last_30_days_boqs)} documents")

            performance_data.append(user_metrics)

        print("--- Finished processing all sales users ---")
        return performance_data
    
    except Exception as e:
        print(f"An error occurred in get_sales_performance_metrics: {e}")
        frappe.throw(f"An unexpected error occurred: {e}")
