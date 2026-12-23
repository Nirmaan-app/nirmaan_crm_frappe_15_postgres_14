// src/pages/BOQS/BOQs.tsx
import { useViewport } from "@/hooks/useViewPort";
import { BoqList } from "./BoqList";
import { BOQ } from "./BOQ";
import { useStateSyncedWithParams } from "@/hooks/useSearchParamsManager";
import { useDialogStore } from "@/store/dialogStore";
import { Plus } from "lucide-react";
import { BoqTableView } from "./components/BoqTableView";

const DesktopPlaceholder = () => (
    <div className="flex h-full items-center justify-center rounded-lg border-2 border-dashed border-muted-foreground/30 bg-secondary">
        <span className="text-muted-foreground">Please select a BOQ from the list</span>
    </div>
);

export const BOQs = () => {
    const { isMobile } = useViewport();
    const [id, setId] = useStateSyncedWithParams<string>("id", "");
    const { openNewBoqDialog } = useDialogStore();

    if (isMobile) {
        return <BoqList />;
    }

    if (!isMobile) {
        return (
            <div className="flex flex-col h-[calc(100vh-var(--navbar-height)-80px)]">
                {/* <div className="p-4 border-b bg-background rounded-t-lg flex items-center justify-between flex-shrink-0">
                    <h2 className="text-lg font-semibold">All BOQs</h2>
                    <button onClick={openNewBoqDialog} className="h-9 px-4 py-2 bg-destructive text-white rounded-lg flex items-center justify-center gap-2">
                        <Plus size={20} /> Add New BOQ
                    </button>
                </div> */}
                {/* FIX: Removed overflow-hidden and added min-h-0 */}
                <div className="flex-1 min-h-0 bg-background rounded-b-lg border-x border-b">
                    <BoqTableView
                        isStandalonePage={true}
                        className="h-full" // FIX: Ensure BoqTableView itself fills its container
                    />
                </div>
            </div>
        );
    }

    return (
        <div className="grid grid-cols-[400px,1fr] gap-6 h-[calc(100vh-var(--navbar-height)-80px)]">
            {/* Master Panel (Left) */}

      <div className="bg-background rounded-lg border flex flex-col min-h-0">
           <div className="p-4 border-b flex-shrink-0">
                <h2 className="text-lg font-semibold">Projects</h2>
            </div>   
              <div className="flex-1 overflow-y-auto min-h-0 p-4">
   
                <BoqList
                    onBoqSelect={setId}
                    activeBoqId={id}
                />
                </div>

           
        <div className="p-4 border-t flex-shrink-0">
                    <button onClick={openNewBoqDialog} className="w-full h-12 bg-destructive text-white rounded-lg flex items-center justify-center gap-2">
                        <Plus size={20} /> Add New Project
                    </button>
                </div>
            </div>

            {/* Detail Panel (Right) */}
            <div className="bg-background rounded-lg border min-h-0">

        <div className="h-full overflow-y-auto p-4">
                {id ? <BOQ /> : <DesktopPlaceholder />}
                    </div>
            </div>
        </div>
    );
};
