import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { SmoothScroll } from '@/components/motion/SmoothScroll';
import { Layout } from '@/components/layout/Layout';
import { useAuth } from '@/hooks/useAuth';
import { Today } from '@/pages/Today';
import { Login } from '@/pages/Login';
import { Feed } from '@/pages/Feed';
import { Search } from '@/pages/Search';
import { System } from '@/pages/System';
import { Settings } from '@/pages/Settings';
import { Saved } from '@/pages/Saved';
import { Applications } from '@/pages/Applications';
import { JobDetail } from '@/pages/JobDetail';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60 * 1000,
      retry: false,
      refetchOnWindowFocus: false,
    },
  },
});

function PrivateRoutes() {
  const { user, isLoading } = useAuth();
  if (isLoading) return <div role="status">Checking session…</div>;
  return user ? <Outlet /> : <Navigate to="/signin" replace />;
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <SmoothScroll />
        <Routes>
          <Route path="/signin" element={<Login />} />
          <Route path="/" element={<Layout><Today /></Layout>} />
          <Route path="/jobs" element={<Layout><Feed /></Layout>} />
          <Route path="/jobs/:id" element={<Layout><JobDetail /></Layout>} />
          <Route path="/system" element={<Layout><System /></Layout>} />
          <Route element={<PrivateRoutes />}>
            <Route path="/saved" element={<Layout><Saved /></Layout>} />
            <Route path="/applications" element={<Layout><Applications /></Layout>} />
            <Route path="/search" element={<Layout><Search /></Layout>} />
            <Route path="/settings" element={<Layout><Settings /></Layout>} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
