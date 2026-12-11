import SharedLanguage from "@calc-translation/ui/components/settings/language";
import { useLanguageCode } from "../../hooks/use-language-code";

export default function Language() {
  const { setLanguageCode, targetLanguage, setTargetLanguage } = useLanguageCode();
  const handleLanguageChange = (language) => {
    setLanguageCode(language);
    setTargetLanguage(language);
  };
  return <SharedLanguage targetLanguage={targetLanguage} onLanguageChange={handleLanguageChange} />;
}
