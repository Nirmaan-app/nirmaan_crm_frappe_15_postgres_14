import { useMemo } from "react";
import { useFrappeGetDocList } from "frappe-react-sdk";
import { Skeleton } from "@/components/ui/skeleton";
import { PendingEstimationsTable } from "./PendingEstimationsTable";
import { isAdminRole } from "@/utils/roles";
import { useCrmPeople } from "@/hooks/useCrmPeople";

const TARGET_STATUSES = new Set(["new", "in progress", "in-progress", "partial boq submitted", "revision pending", "hold"]);
const EXCLUDED_PROJECT_STATUSES = new Set(["won", "lost", "dropped", "hold"]);
const normalizeStatus = (status: string) => (status || "").toLowerCase().replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim();

export const BoqBcsReviewTable = () => {
    // role based access
    const role = localStorage.getItem("role");
    const isEstimationLead = role === "CRM Estimations lead Profile" || role === "CRM Estimations Lead Profile" || isAdminRole(role);
    const isEstimationsTeam = role === "CRM Estimations User Profile" || role === "Nirmaan Estimates User Profile" || isEstimationLead;
    const userEmail = localStorage.getItem("userId") || "";

    const { data: estimations, isLoading: estimationsLoading } = useFrappeGetDocList<any>(
        "CRM Project Estimation",
        {
          fields: ["name", "parent_project", "title", "package_name", "document_type", "value", "link", "status", "sub_status", "deadline", "remarks", "assigned_to", "creation", "modified"],
          limit: 0,
        },
        "home-boqbcs-review-estimations"
    );

    const { data: projects, isLoading: projectsLoading } = useFrappeGetDocList<any>(
        "CRM BOQ",
        {
          fields: ["name", "boq_name", "company", "boq_status"],
          limit: 0,
        },
        "home-boqbcs-review-projects"
    );

    const { data: teamUsers, isLoading: usersLoading } = useCrmPeople<any>(
        {
          fields: ["name", "full_name"],
          limit: 0,
        },
        "home-boqbcs-review-users"
    );

    const projectMap = useMemo(() => {
        const map = new Map<string, any>();
        (projects || []).forEach((project: any) => {
          map.set(project.name, project);
        });
        return map;
      }, [projects]);

    const userNameMap = useMemo(() => {
        const map = new Map<string, string>();
        (teamUsers || []).forEach((user: any) => {
            map.set(user.name, user.full_name || user.name);
        });
        return map;
    }, [teamUsers]);

    const pendingWipEstimations = useMemo(() => {
        const items = (estimations || []).filter((item: any) => {
            if (!TARGET_STATUSES.has(normalizeStatus(item.status))) return false;
            const project = projectMap.get(item.parent_project);
            if (project && EXCLUDED_PROJECT_STATUSES.has(normalizeStatus(project.boq_status))) return false;
            return true;
        });
        // Admin and leads see all tasks
        if (isEstimationLead) return items;
        // Regular estimation users see only their own assigned tasks
        return items.filter((item: any) => {
            const assignee = (item.assigned_to || "").trim();
            return assignee === userEmail;
        });
    }, [estimations, projectMap, isEstimationLead, userEmail]);

    if (estimationsLoading || projectsLoading || usersLoading) {
        return (
          <div className="space-y-3 rounded-lg border border-gray-200 bg-white p-4">
            <Skeleton className="h-8 w-48" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        );
      }

    return (
        <div className="space-y-4">
           <PendingEstimationsTable
             items={pendingWipEstimations}
             projectMap={projectMap}
             userNameMap={userNameMap}
             isEstimationsTeam={isEstimationsTeam}
             title="Pending Tasks"
           />
        </div>
    )
}
