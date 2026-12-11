import SharedProtectedRoute from "@calc-translation/ui/components/auth/protected-route";
import { useAuth } from "../../context/auth";

export default function ProtectedRoute(props) {
  const { user, isLoading } = useAuth();
  return <SharedProtectedRoute {...props} user={user} isLoading={isLoading} />;
}
