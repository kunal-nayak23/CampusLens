import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import VisualQA from "./pages/VisualQA.jsx";
import Digest from "./pages/Digest.jsx";
import DotConnector from "./pages/DotConnector.jsx";
import GeminiTest from "./pages/GeminiTest.jsx";
import NotFound from "./pages/NotFound.jsx";
import { MODULES } from "./modules.js";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path={MODULES.visual_qa.path} element={<VisualQA />} />
        <Route path={MODULES.digest.path} element={<Digest />} />
        <Route path={MODULES.dot_connector.path} element={<DotConnector />} />
        <Route path="/gemini-test" element={<GeminiTest />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
