import SharedUiLanguageToggle from "@calc-translation/ui/components/settings/ui-translation";
import { useLanguageCode } from "../../hooks/use-language-code";

export default function UiLanguageToggle() {
  const { targetLanguage, uiLanguage, setUiLanguage } = useLanguageCode();
  return <SharedUiLanguageToggle targetLanguage={targetLanguage} uiLanguage={uiLanguage} setUiLanguage={setUiLanguage} />;
}
