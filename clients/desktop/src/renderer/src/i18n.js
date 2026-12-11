import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import en from "@calc-translation/ui/translations/en";
import es from "@calc-translation/ui/translations/es";
import zh from "@calc-translation/ui/translations/zh";
import id from "@calc-translation/ui/translations/id";
import desktopOverrides from "./locales/desktop-overrides.json";

i18n.use(initReactI18next).init({
  resources: Object.fromEntries(
    Object.entries({ en, es, zh, id }).map(([language, translations]) => [
      language,
      { translation: { ...translations, ...desktopOverrides[language] } },
    ]),
  ),

  lng: "en",
  fallbackLng: "en",

  interpolation: {
    escapeValue: false,
  },
});

export default i18n;
