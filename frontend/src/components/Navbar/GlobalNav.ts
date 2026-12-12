import { ReactNode, isValidElement } from "react";

interface LangMap {
  en: ReactNode;
  [s: string]: ReactNode;
}

function isLangMap(obj: LangMap): obj is LangMap {
  return Object.hasOwn(obj, "en");
}

function getTitle(title: ReactNode | LangMap, lang: string) {
  if (title === undefined || title === null) return undefined;
  if (
    typeof title === "string" ||
    typeof title === "number" ||
    typeof title === "boolean" ||
    typeof title === "bigint" ||
    Array.isArray(title)
  )
    return title;
  if (isValidElement(title)) {
    return title;
  }
  const langMap = title as LangMap;
  if (isLangMap(langMap)) {
    return langMap[lang] ?? langMap.en;
  }
  return undefined;
}

/**
 *
 * @param items List of Items
 * @param lang language code (eg. "en" or "de")
 *
 * Takes an Item array and returns an Item array where every title is in the target language if possible, defaults to "en" if unavailable
 */
export function translate(items: NavItem[], lang: string): NavItem[] {
  return items.map(item => ({
    ...item,
    title: getTitle(item.title, lang),
    childItems: item.childItems
      ? translate(item.childItems, lang)
      : item.childItems,
  }));
}

export interface NavItem {
  /**
   * Title, either string or map with key: language, value: translation, please always provide english
   */
  title?: ReactNode | LangMap;
  indicator?: ReactNode;
  childItems?: NavItem[];
  href?: string;
}
