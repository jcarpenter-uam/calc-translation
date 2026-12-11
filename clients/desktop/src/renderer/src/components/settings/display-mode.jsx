import SharedDisplayMode from "@calc-translation/ui/components/settings/display-mode";
import { useSettings } from "../../context/settings.jsx";

export default function DisplayMode() {
  const { displayMode, setDisplayMode } = useSettings();
  return <SharedDisplayMode displayMode={displayMode} setDisplayMode={setDisplayMode} />;
}
