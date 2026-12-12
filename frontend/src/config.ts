import { NavItem } from "./components/Navbar/GlobalNav";

export interface ConfigV1 {
  logo: string;
  signet: string;
  primaryColor: string;
  privacy: string;
  disclaimer: string;
  copyright: string;
  socialMedia: {
    type: "facebook" | "twitter" | "instagram" | "email";
    link: string;
  }[];
  languages: { key: string; label: string }[];
  homepage?: string;
  externalNav: NavItem[];
}

export interface ConfigV2Name {
  en: string;
  [key: string]: string;
}

export interface ConfigV2Languages {
  code: string;
  name: ConfigV2Name;
  isDefault?: boolean;
}

export interface ConfigV2LogoSet {
  subOrgsMustInclude: boolean | null;
  monoBlackPng: string;
  monoBlackSvg: string;
  monoWhitePng: string;
  monoWhiteSvg: string;
  colorDarkPng: string;
  colorDarkSvg: string;
  colorLightPng: string;
  colorLightSvg: string;
}

export interface ConfigV2SignetSet {
  monoBlackPng: string;
  monoBlackSvg: string;
  monoWhitePng: string;
  monoWhiteSvg: string;
  colorDarkPng: string;
  colorDarkSvg: string;
  colorLightPng: string;
  colorLightSvg: string;
}

export interface ConfigV2ColorSet {
  primary: string;
  onPrimary: string;
  secondary?: string;
  onSecondary?: string;
  darkBackground?: string;
  lightBackground?: string;
}

export interface ConfigV2Styling {
  colorSet: ConfigV2ColorSet;
  fontFamily?: string[];
}

export interface ConfigV2Contact {
  platform: string;
  name: ConfigV2Name | string;
  description: ConfigV2Name;
  handle?: string;
  link?: string;
}

export interface ConfigV2Children {
  title: ConfigV2Name | string;
  link: string;
}

export interface ConfigV2GlobalNavbar {
  title: ConfigV2Name | string;
  children: ConfigV2Children[];
}

export interface ConfigV2 {
  readonly _version: 2;
  languages: ConfigV2Languages[];
  fullName: ConfigV2Name | string;
  shortName: string;
  copyrightNote: string;
  disclaimerLink: string;
  privacyLink: string;
  homepageLink: string;
  favicon: string;
  logoSet: ConfigV2LogoSet;
  signetSet: ConfigV2SignetSet;
  styling: ConfigV2Styling;
  contact: ConfigV2Contact[];
  globalNavbar: ConfigV2GlobalNavbar[];
}

const defaultConfigOptions = {
  _version: 2,
  contact: [
    {
      description: {
        de: "Folge uns auf Instagram",
        en: "Follow us on Instagram",
      },
      handle: "vsethz",
      link: "https://www.instagram.com/vsethz",
      name: "VSETH Instagram",
      platform: "instagram",
    },
    {
      description: {
        de: "Schick uns eine Mail",
        en: "Send us a mail",
      },
      handle: "vseth@vseth.ethz.ch",
      link: "mailto:vseth@vseth.ethz.ch",
      name: {
        de: "Mailadresse",
        en: "Mail address",
      },
      platform: "email",
    },
  ],
  copyrightNote: "Copyright 2026 VSETH",
  disclaimerLink: "https://account.vseth.ethz.ch/impressum",
  favicon: "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/favicon.ico",
  fullName: {
    de: "Verband der Studierenden an der ETH Z\u00fcrich",
    en: "Student Union of ETH",
  },
  globalNavbar: [
    {
      children: [
        {
          link: "https://vseth.ethz.ch/angebot/#musikzimmer",
          title: {
            de: "Musikzimmer",
            en: "Music Rooms",
          },
        },
        {
          link: "https://bb.vseth.ethz.ch/frontend.php",
          title: {
            de: "B\u00fccherb\u00f6rse",
            en: "Book market",
          },
        },
        {
          link: "https://stuz.vseth.ethz.ch/",
          title: {
            de: "Eventr\u00e4ume",
            en: "Event rooms",
          },
        },
        {
          link: "https://vseth.ethz.ch/polykum-2/",
          title: "Polykum",
        },
        {
          link: "https://account.vseth.ethz.ch/",
          title: "VSETH Account",
        },
      ],
      title: "Services",
    },
    {
      children: [
        {
          link: "https://challenge.swiss/",
          title: "Challenge",
        },
        {
          link: "https://debate.ethz.ch/",
          title: "Debattierclub",
        },
        {
          link: "https://ethicsforum.ethz.ch/",
          title: "ETHics Forum",
        },
        {
          link: "https://exbeerience.ch/",
          title: "ExBeerience",
        },
        {
          link: "https://filmstelle.ch/",
          title: "Filmstelle",
        },
        {
          link: "https://flik.ethz.ch/",
          title: "FliK",
        },
        {
          link: "https://polymesse.ch/",
          title: "Polymesse",
        },
        {
          link: "https://fotokommission.ch/",
          title: "Fotokommission",
        },
        {
          link: "https://geco.ethz.ch/",
          title: "GECo",
        },
        {
          link: "https://www.kulturstelle.ch/",
          title: "Kulturstelle",
        },
        {
          link: "https://ethmun.org/",
          title: "ETH MUN",
        },
        {
          link: "https://www.nightline.ch/",
          title: "Nightline",
        },
        {
          link: "https://papperlapub.ethz.ch/",
          title: "Papperlapub",
        },
        {
          link: "https://vseth.ethz.ch/language/de/polykum-2/",
          title: "Polykum",
        },
        {
          link: "https://sek.vseth.ethz.ch/",
          title: "SEK",
        },
        {
          link: "https://ssc.ethz.ch/en/",
          title: "SSC",
        },
        {
          link: "https://thealternative.ethz.ch/",
          title: "TheAlternative",
        },
        {
          link: "https://tanzquotient.org/",
          title: "TQ",
        },
      ],
      title: {
        de: "Kommissionen",
        en: "Committees",
      },
    },
    {
      children: [
        {
          link: "https://aiv.ethz.ch",
          title: "AIV",
        },
        {
          link: "https://amiv.ethz.ch",
          title: "AMIV",
        },
        {
          link: "https://apv.ethz.ch",
          title: "APV",
        },
        {
          link: "https://www.architektura.ethz.ch",
          title: "Architektura",
        },
        {
          link: "https://bsa.ethz.ch",
          title: "BSA",
        },
        {
          link: "https://erfa.ethz.ch",
          title: "Erfa",
        },
        {
          link: "https://gesswho.ethz.ch",
          title: "GessWho!",
        },
        {
          link: "https://geso.ethz.ch",
          title: "GESO",
        },
        {
          link: "https://www.heat.ethz.ch",
          title: "HeaT",
        },
        {
          link: "https://msa.ethz.ch",
          title: "MSA",
        },
        {
          link: "https://smw.ethz.ch",
          title: "SMW",
        },
        {
          link: "https://www.ufo.ethz.ch",
          title: "UFO",
        },
        {
          link: "https://vcs.ethz.ch",
          title: "VCS",
        },
        {
          link: "https://vebis.ch",
          title: "VeBiS",
        },
        {
          link: "https://vial.ethz.ch",
          title: "VIAL",
        },
        {
          link: "https://vis.ethz.ch",
          title: "VIS",
        },
        {
          link: "https://www.vmp.ethz.ch",
          title: "VMP",
        },
      ],
      title: {
        de: "Fachvereine",
        en: "Student associations",
      },
    },
  ],
  homepageLink: "https://vseth.ethz.ch",
  languages: [
    {
      code: "en",
      isDefault: true,
      name: {
        de: "Englisch",
        en: "English",
      },
    },
    {
      code: "de",
      name: {
        de: "Deutsch",
        en: "German",
      },
    },
  ],
  logoSet: {
    colorDarkPng:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/logo.png",
    colorDarkSvg:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/logo.svg",
    colorLightPng:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/logo.png",
    colorLightSvg:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/logo-invers.svg",
    monoBlackPng:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/logo-mono.png",
    monoBlackSvg:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/logo-mono.svg",
    monoWhitePng:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/logo-mono.png",
    monoWhiteSvg:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/logo-mono-white.svg",
    subOrgsMustInclude: null,
  },
  privacyLink: "https://account.vseth.ethz.ch/legal/privacy",
  shortName: "VSETH",
  signetSet: {
    colorDarkPng:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/signet.png",
    colorDarkSvg:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/signet.svg",
    colorLightPng:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/signet.png",
    colorLightSvg:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/signet.svg",
    monoBlackPng:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/signet-mono.png",
    monoBlackSvg:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/signet-mono.svg",
    monoWhitePng:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/signet-mono.png",
    monoWhiteSvg:
      "https://static.vseth.ethz.ch/assets/vseth-0000-vseth/signet-mono.svg",
  },
  styling: {
    colorSet: {
      onPrimary: "#ffffff",
      primary: "#009fe3",
    },
  },
} satisfies ConfigV2;

export const config: ConfigV1 | ConfigV2 =
  (
    window as unknown as {
      configOptions?: ConfigV1 | ConfigV2;
    }
  ).configOptions ?? defaultConfigOptions;

// For Typescript narrowing
function isV2(config: ConfigV1 | ConfigV2): config is ConfigV2 {
  // eslint-disable-next-line @typescript-eslint/no-unnecessary-condition
  return "_version" in config && config._version === 2;
}

export const primaryColor = isV2(config)
  ? config.styling.colorSet.primary
  : config.primaryColor;
export const logo = isV2(config)
  ? {
      darkMode: config.logoSet.monoWhiteSvg,
      lightMode: config.logoSet.monoBlackSvg,
    }
  : {
      darkMode: config.logo,
      lightMode: config.logo,
    };
export const signet = isV2(config)
  ? {
      darkMode: config.signetSet.monoWhiteSvg,
      lightMode: config.signetSet.monoBlackSvg,
    }
  : {
      darkMode: config.signet,
      lightMode: config.signet,
    };
export const homepage = isV2(config)
  ? config.homepageLink
  : (config.homepage ?? "/");
export const disclaimer = isV2(config)
  ? config.disclaimerLink
  : config.disclaimer;
export const privacy = isV2(config) ? config.privacyLink : config.privacy;

function v2NavbarToNavItem(
  globalNavbar: readonly ConfigV2GlobalNavbar[],
): NavItem[] {
  return globalNavbar.map(item => ({
    title: item.title,
    childItems: item.children.map(child => ({
      title: child.title,
      href: child.link,
    })),
  }));
}
export const externalNav = isV2(config)
  ? v2NavbarToNavItem(config.globalNavbar)
  : config.externalNav;
