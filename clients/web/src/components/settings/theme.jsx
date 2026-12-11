import SharedTheme from "@calc-translation/ui/components/settings/theme";
import { useTheme } from "../../context/theme.jsx";

export default function Theme() {
  const { darkMode, setDarkMode } = useTheme();
  return <SharedTheme darkMode={darkMode} setDarkMode={setDarkMode} />;
}
