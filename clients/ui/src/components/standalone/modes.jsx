import React, { useState, useRef, useEffect } from "react";
import {
  BiCaptions,
  BiMicrophone,
  BiUser,
  BiSelectMultiple,
  BiConversation,
  BiHeadphone,
  BiLogoZoom,
  BiPlay,
  BiX,
  BiCheck,
} from "react-icons/bi";
import { useTranslation } from "react-i18next";
import { languages } from "./supported-langs.jsx";

function LanguageMultiSelect({
  selectedLangs,
  setSelectedLangs,
  maxSelections,
  label,
  accent = "blue",
  helperText,
  placeholderText,
  noLanguagesText,
  selectedCountText,
}) {
  const [search, setSearch] = useState("");
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    function handleClickOutside(event) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setIsOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const toggleLanguage = (lang) => {
    const isSelected = selectedLangs.some((l) => l.code === lang.code);
    let nextSelectedCount = selectedLangs.length;

    if (isSelected) {
      nextSelectedCount = selectedLangs.length - 1;
      setSelectedLangs(selectedLangs.filter((l) => l.code !== lang.code));
    } else {
      if (selectedLangs.length >= maxSelections) return;
      nextSelectedCount = selectedLangs.length + 1;
      setSelectedLangs([...selectedLangs, lang]);
    }

    setSearch("");
    if (nextSelectedCount >= maxSelections) {
      setIsOpen(false);
    } else {
      setTimeout(() => {
        inputRef.current?.focus();
      }, 0);
    }
  };

  const filteredLanguages = languages.filter((lang) =>
    lang.name.toLowerCase().includes(search.toLowerCase()),
  );

  const handleInputKeyDown = (e) => {
    if (e.key === "Enter" && filteredLanguages.length > 0) {
      e.preventDefault();
      toggleLanguage(filteredLanguages[0]);
    } else if (
      e.key === "Backspace" &&
      search === "" &&
      selectedLangs.length > 0
    ) {
      const newLangs = [...selectedLangs];
      newLangs.pop();
      setSelectedLangs(newLangs);
    }
  };

  const isBlue = accent === "blue";
  const pillClass = isBlue
    ? "bg-blue-500/10 text-blue-700 dark:text-blue-300 border-blue-500/20"
    : "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/20";
  const focusClass = isBlue
    ? "focus-within:ring-blue-500/50 focus-within:border-blue-500"
    : "focus-within:ring-emerald-500/50 focus-within:border-emerald-500";
  const selectedColorClass = isBlue
    ? "bg-blue-500/10 text-blue-700 dark:text-blue-300 cursor-pointer"
    : "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 cursor-pointer";

  return (
    <div className="relative" ref={dropdownRef}>
      <div className="flex justify-between items-end mb-2">
        <label className="block text-zinc-600 dark:text-zinc-400 text-sm font-medium">
          {label}
        </label>
        <span
          className={`text-xs ${selectedLangs.length >= maxSelections ? "text-orange-500 dark:text-orange-400" : "text-zinc-600 dark:text-zinc-500"}`}
        >
          {selectedCountText}
        </span>
      </div>

      <div
        className={`w-full min-h-[50px] px-3 py-2 bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-700 rounded-xl flex flex-wrap gap-2 items-center cursor-pointer transition-all focus-within:ring-2 ${focusClass}`}
        onClick={() => {
          setIsOpen(true);
          inputRef.current?.focus();
        }}
      >
        {selectedLangs.map((lang) => (
          <span
            key={lang.code}
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border text-sm animate-in zoom-in-95 duration-200 ${pillClass}`}
          >
            <img
              src={
                lang.flag.startsWith("http")
                  ? lang.flag
                  : `https://flagcdn.com/${lang.flag}.svg`
              }
              alt=""
              className="w-4 h-4 rounded-full object-cover"
            />
            {lang.name}
            <button
              onClick={(e) => {
                e.stopPropagation();
                toggleLanguage(lang);
              }}
              className="hover:text-white transition-colors"
            >
              <BiX className="w-4 h-4" />
            </button>
          </span>
        ))}

        <input
          ref={inputRef}
          type="text"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setIsOpen(true);
          }}
          onKeyDown={handleInputKeyDown}
          onFocus={() => setIsOpen(true)}
          placeholder={selectedLangs.length === 0 ? placeholderText : ""}
          className="bg-transparent border-none outline-none text-zinc-900 dark:text-zinc-200 placeholder-zinc-400 dark:placeholder-zinc-500 flex-grow min-w-[20px] py-1 cursor-pointer"
        />
      </div>

      {isOpen && (
        <div className="absolute z-50 w-full mt-2 bg-white dark:bg-zinc-900 border border-zinc-300 dark:border-zinc-700 rounded-xl shadow-xl max-h-60 overflow-y-auto overflow-x-hidden scrollbar-none">
          {filteredLanguages.length > 0 ? (
            filteredLanguages.map((lang) => {
              const isSelected = selectedLangs.some(
                (l) => l.code === lang.code,
              );
              const isDisabled =
                !isSelected && selectedLangs.length >= maxSelections;

              return (
                <button
                  key={lang.code}
                  disabled={isDisabled}
                  onClick={() => toggleLanguage(lang)}
                  className={`w-full text-left px-4 py-3 flex items-center justify-between transition-colors ${
                    isSelected
                      ? selectedColorClass
                      : isDisabled
                        ? "opacity-50 cursor-not-allowed text-zinc-500"
                        : "text-zinc-700 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800 cursor-pointer"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <img
                      src={
                        lang.flag.startsWith("http")
                          ? lang.flag
                          : `https://flagcdn.com/${lang.flag}.svg`
                      }
                      alt=""
                      className={`w-5 h-5 rounded-full object-cover ${isDisabled ? "grayscale opacity-50" : ""}`}
                    />
                    <span>{lang.name}</span>
                  </div>
                  {isSelected && <BiCheck className="w-5 h-5" />}
                </button>
              );
            })
          ) : (
            <div className="px-4 py-3 text-zinc-500 text-center text-sm">
              {noLanguagesText}
            </div>
          )}
        </div>
      )}

      {helperText && (
        <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-2">
          {helperText}
        </p>
      )}
    </div>
  );
}

export default function TranslationModes({ onSubmit, tourIdSuffix, compact = false }) {
  const { t } = useTranslation();
  const [selectedLangs, setSelectedLangs] = useState([]);
  const [twoWayLangs, setTwoWayLangs] = useState([]);

  const handleOneWayStart = () => {
    const hints = selectedLangs.map((l) => l.code);
    onSubmit({
      mode: "host",
      languageHints: hints,
      translationType: "one_way",
    });
  };

  const handleTwoWayStart = () => {
    if (twoWayLangs.length !== 2) {
      return;
    }

    const [langA, langB] = twoWayLangs;

    onSubmit({
      mode: "host",
      languageHints: [langA.code, langB.code],
      translationType: "two_way",
      languageA: langA.code,
      languageB: langB.code,
    });
  };

  return (
    <section className="w-full py-10 px-6 flex justify-center">
      <div className="max-w-7xl w-full grid md:grid-cols-2 gap-20">
        {/* === One-Way === */}
        <div
          id={`standalone-one-way-card-${tourIdSuffix}`}
          className="flex flex-col h-full p-6 rounded-2xl bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-700/50 hover:border-zinc-300 dark:hover:border-zinc-600 transition-all duration-300 shadow-sm"
        >
          <div className="flex-grow">
            <OneWay />
          </div>

          <div className="mt-8 space-y-4">
            <LanguageMultiSelect
              selectedLangs={selectedLangs}
              setSelectedLangs={setSelectedLangs}
              maxSelections={5}
              label={t("standalone_one_way_spoken_languages")}
              accent="blue"
              helperText={t("standalone_one_way_spoken_languages_helper")}
              placeholderText={t("standalone_language_picker_placeholder")}
              noLanguagesText={t("standalone_language_picker_no_results")}
              selectedCountText={t(
                "standalone_language_picker_selected_count",
                {
                  count: selectedLangs.length,
                  max: 5,
                },
              )}
            />

            <button
              type="button"
              onClick={handleOneWayStart}
              className={`cursor-pointer group w-full flex items-center justify-center bg-gradient-to-r from-blue-600 to-blue-500 text-white font-bold rounded-xl shadow-lg shadow-blue-900/20 hover:shadow-blue-500/30 hover:scale-[1.02] active:scale-[0.98] transition-all duration-200 ${compact ? "gap-2 px-4 py-2.5 text-sm" : "gap-3 px-6 py-4 text-lg"}`}
            >
              <div className="p-1 bg-white/20 rounded-full group-hover:bg-white/30 transition-colors">
                <BiPlay className={compact ? "w-4 h-4 ml-0.5" : "w-6 h-6 ml-0.5"} />
              </div>
              {t("standalone_one_way_start")}
            </button>
            <p className="text-center text-zinc-500 dark:text-zinc-400 text-sm mt-3">
              {t("standalone_one_way_footer")}
            </p>
          </div>
        </div>

        {/* === Two-Way === */}
        <div
          id={`standalone-two-way-card-${tourIdSuffix}`}
          className="flex flex-col h-full p-6 rounded-2xl bg-zinc-50 dark:bg-zinc-800/50 border border-zinc-200 dark:border-zinc-700/50 hover:border-zinc-300 dark:hover:border-zinc-600 transition-all duration-300 shadow-sm"
        >
          <div className="flex-grow">
            <TwoWay />
          </div>

          <div className="mt-8 space-y-4">
            <LanguageMultiSelect
              selectedLangs={twoWayLangs}
              setSelectedLangs={setTwoWayLangs}
              maxSelections={2}
              label={t("standalone_two_way_language_pair")}
              accent="emerald"
              helperText={t("standalone_two_way_language_pair_helper")}
              placeholderText={t("standalone_language_picker_placeholder")}
              noLanguagesText={t("standalone_language_picker_no_results")}
              selectedCountText={t(
                "standalone_language_picker_selected_count",
                {
                  count: twoWayLangs.length,
                  max: 2,
                },
              )}
            />

            <button
              type="button"
              onClick={handleTwoWayStart}
              disabled={twoWayLangs.length !== 2}
              className={`cursor-pointer group w-full flex items-center justify-center bg-gradient-to-r from-emerald-600 to-emerald-500 text-white font-bold rounded-xl shadow-lg shadow-emerald-900/20 hover:shadow-emerald-500/30 hover:scale-[1.02] active:scale-[0.98] transition-all duration-200 disabled:opacity-60 disabled:cursor-not-allowed disabled:hover:scale-100 ${compact ? "gap-2 px-4 py-2.5 text-sm" : "gap-3 px-6 py-4 text-lg"}`}
            >
              <div className="p-1 bg-white/20 rounded-full group-hover:bg-white/30 transition-colors">
                <BiPlay className={compact ? "w-4 h-4 ml-0.5" : "w-6 h-6 ml-0.5"} />
              </div>
              {t("standalone_two_way_start")}
            </button>

            {twoWayLangs.length !== 2 && (
              <p className="text-center text-orange-400 text-sm">
                {t("standalone_two_way_select_exactly_two")}
              </p>
            )}

            <p className="text-center text-zinc-500 dark:text-zinc-400 text-sm mt-3">
              {t("standalone_two_way_footer")}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

function FeatureItem({ icon, title, desc, color = "blue" }) {
  const colors = {
    blue: "group-hover:bg-blue-500/10 group-hover:text-blue-400",
    emerald: "group-hover:bg-emerald-500/10 group-hover:text-emerald-400",
  };

  return (
    <div className="flex items-start space-x-4 group">
      <div
        className={`shrink-0 p-3 bg-zinc-100 dark:bg-zinc-900 rounded-lg text-zinc-600 dark:text-zinc-400 transition-colors duration-300 mt-1 ${colors[color]}`}
      >
        {icon}
      </div>
      <div>
        <h4 className="text-zinc-900 dark:text-zinc-200 group-hover:text-zinc-700 dark:group-hover:text-white font-medium text-lg transition-colors">
          {title}
        </h4>
        <p className="text-zinc-600 dark:text-zinc-400 text-sm mt-1 leading-relaxed">
          {desc}
        </p>
      </div>
    </div>
  );
}

function OneWay() {
  const { t } = useTranslation();
  return (
    <div className="space-y-10 h-full flex flex-col">
      <div>
        <h2 className="text-3xl md:text-4xl font-bold text-zinc-900 dark:text-white leading-tight mb-6">
          {t("standalone_one_way_title")}
        </h2>
        <p className="text-zinc-600 dark:text-zinc-400 text-lg leading-relaxed">
          {t("standalone_one_way_description_prefix")}
          <span className="text-zinc-900 dark:text-white font-semibold">
            {" "}
            {t("standalone_one_way_description_highlight")}
          </span>
          .
        </p>
      </div>

      <div className="space-y-6">
        <FeatureItem
          color="blue"
          icon={<BiCaptions className="w-6 h-6" />}
          title={t("standalone_one_way_feature_read_title")}
          desc={t("standalone_one_way_feature_read_desc")}
        />
        <FeatureItem
          color="blue"
          icon={<BiMicrophone className="w-6 h-6" />}
          title={t("standalone_one_way_feature_speak_title")}
          desc={t("standalone_one_way_feature_speak_desc")}
        />
        <FeatureItem
          color="blue"
          icon={<BiUser className="w-6 h-6" />}
          title={t("standalone_one_way_feature_easy_title")}
          desc={t("standalone_one_way_feature_easy_desc")}
        />
        <FeatureItem
          color="blue"
          icon={<BiLogoZoom className="w-6 h-6" />}
          title={t("standalone_one_way_feature_zoom_title")}
          desc={t("standalone_one_way_feature_zoom_desc")}
        />
      </div>
    </div>
  );
}

function TwoWay() {
  const { t } = useTranslation();
  return (
    <div className="space-y-10 h-full flex flex-col">
      <div>
        <h2 className="text-3xl md:text-4xl font-bold text-zinc-900 dark:text-white leading-tight mb-6">
          {t("standalone_two_way_title")}
        </h2>
        <p className="text-zinc-600 dark:text-zinc-400 text-lg leading-relaxed">
          {t("standalone_two_way_description_prefix")}{" "}
          <span className="text-zinc-900 dark:text-white font-semibold">
            {t("standalone_two_way_description_highlight")}
          </span>
          , {t("standalone_two_way_description_suffix")}
        </p>
      </div>

      <div className="space-y-6">
        <FeatureItem
          color="emerald"
          icon={<BiSelectMultiple className="w-6 h-6" />}
          title={t("standalone_two_way_feature_host_title")}
          desc={t("standalone_two_way_feature_host_desc")}
        />
        <FeatureItem
          color="emerald"
          icon={<BiConversation className="w-6 h-6" />}
          title={t("standalone_two_way_feature_dialogue_title")}
          desc={t("standalone_two_way_feature_dialogue_desc")}
        />
        <FeatureItem
          color="emerald"
          icon={<BiHeadphone className="w-6 h-6" />}
          title={t("standalone_two_way_feature_channel_title")}
          desc={t("standalone_two_way_feature_channel_desc")}
        />
      </div>
    </div>
  );
}
