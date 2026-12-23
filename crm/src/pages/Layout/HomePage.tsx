// src/pages/Layout/HomePage.tsx
import { HomeHeader } from "../Home/HomeHeader";
import { useCurrentUser } from "@/hooks/useCurrentUser";
export const HomePage = () => {
    const { isLoading } = useCurrentUser()

    if (isLoading) return <div>Loading</div>

    return (
        <div className="space-y-6">
            <HomeHeader />
        </div>
    )
};
