import SharedDisplayMode from "@calc-translation/ui/components/settings/display-mode";
import { useDisplayMode } from "../../context/display-mode";

export default function DisplayMode() {
  const { displayMode, setDisplayMode } = useDisplayMode();
  return <SharedDisplayMode displayMode={displayMode} setDisplayMode={setDisplayMode} />;
}
