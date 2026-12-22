import { Navigate } from "react-router-dom";
import { useMe } from "../me";
import { SignIn } from "./SignIn";

/** "/" sends organisers and admins to their sessions and everyone else to their attendance. */
export function Home() {
  const { me, loading } = useMe();
  if (loading) return null;
  if (!me) return <SignIn />;
  return <Navigate to={me.is_organiser ? "/sessions" : "/my-attendance"} replace />;
}
