import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { StudioModeProvider } from "./context/StudioModeContext";
import { ToastProvider } from "./context/ToastContext";
import { DashboardPage } from "./pages/DashboardPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { ProjectWorkspacePage } from "./pages/ProjectWorkspacePage";
import { SettingsPage } from "./pages/SettingsPage";
import { TemplatesPage } from "./pages/TemplatesPage";
import { TTSPlaygroundPage } from "./pages/TTSPlaygroundPage";

export function App() {
  return (
    <ErrorBoundary fallbackTitle="Video Studio hit an unexpected UI error">
      <StudioModeProvider>
        <ToastProvider>
          <BrowserRouter>
            <Routes>
              <Route element={<AppShell />}>
                <Route index element={<DashboardPage />} />
                <Route path="projects" element={<ProjectsPage />} />
                <Route path="projects/:id" element={<ProjectWorkspacePage />} />
                <Route path="templates" element={<TemplatesPage />} />
                <Route path="playground" element={<TTSPlaygroundPage />} />
                <Route path="settings" element={<SettingsPage />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </StudioModeProvider>
    </ErrorBoundary>
  );
}
