import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import Overview from "./pages/Overview.jsx";
import Spiders from "./pages/Spiders.jsx";
import SpiderDetail from "./pages/SpiderDetail.jsx";
import Items from "./pages/Items.jsx";
import Quarantine from "./pages/Quarantine.jsx";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="spiders" element={<Spiders />} />
        <Route path="spiders/:id" element={<SpiderDetail />} />
        <Route path="items" element={<Items />} />
        <Route path="quarantine" element={<Quarantine />} />
      </Route>
    </Routes>
  );
}
