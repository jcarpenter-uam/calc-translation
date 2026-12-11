import React from "react";
import { useLocation, Navigate, Outlet } from "react-router-dom";

export default function ProtectedRoute({ adminOnly = false, user, isLoading }) {
  const location = useLocation();

  if (isLoading) {
    return null;
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (adminOnly && !user.is_admin) {
    return <Navigate to="/" replace />;
  }

  return <Outlet />;
}
