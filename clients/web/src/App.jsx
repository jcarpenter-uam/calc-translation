import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import ProtectedRoute from "./components/auth/protected-route";
import Layout from "./components/general/layout";
import Login from "./pages/login";
import LandingPage from "./pages/landing";
import Support from "./pages/support";
import Privacy from "./pages/privacy";
import Terms from "./pages/terms";
import ReviewPage from "./pages/review";
import ScrollToTop from "./components/misc/scroll-to-top";
import OnboardingTour from "./components/misc/onboarding-tour";
import RouteLogger from "./components/misc/route-logger.jsx";
import NotFound from "./pages/not-found";

const AdminPage = lazy(() => import("./pages/admin"));
const SessionPage = lazy(() => import("./pages/session"));
const StandalonePage = lazy(() => import("./pages/standalone"));

export default function App() {
  return (
    <div className="min-h-screen bg-white dark:bg-zinc-900 text-zinc-900 dark:text-zinc-100 transition-colors">
      <BrowserRouter>
        <ScrollToTop />
        <RouteLogger />
        <OnboardingTour />
        <Suspense fallback={null}>
          <Routes>
            <Route element={<Layout />}>
              <Route path="/login" element={<Login />} />
              <Route path="/support" element={<Support />} />
              <Route path="/privacy" element={<Privacy />} />
              <Route path="/terms" element={<Terms />} />
              <Route path="/review" element={<ReviewPage />} />

              <Route element={<ProtectedRoute />}>
                <Route path="/" element={<LandingPage />} />
                <Route path="/standalone/host" element={<StandalonePage />} />
                <Route
                  path="/sessions/:integration/*"
                  element={<SessionPage />}
                />
              </Route>

              <Route element={<ProtectedRoute adminOnly={true} />}>
                <Route path="/admin" element={<AdminPage />} />
              </Route>

              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </Suspense>
      </BrowserRouter>
    </div>
  );
}
