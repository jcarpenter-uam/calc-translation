import SharedTranscript from "@calc-translation/ui/components/session/transcript";
import { useSettings } from "../../context/settings.jsx";

export default function Transcript(props) {
  const { displayMode } = useSettings();
  return <SharedTranscript {...props} displayMode={displayMode} />;
}
