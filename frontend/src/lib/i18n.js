import { useCallback, useState } from 'react';

export const LANGS = { en: 'English', hi: 'हिन्दी', as: 'অসমীয়া', bn: 'বাংলা' };

const UI = {
  en: {
    navMap: 'Map',
    navDashboard: 'Dashboard',
    navReport: 'Field report',
    reportTitle: 'Field incident report',
    reportSub: 'Works offline - reports sync automatically when the network returns.',
    description: 'What happened?',
    descriptionHint: 'e.g. Landslide has blocked the road near the bend',
    type: 'Incident type',
    auto: 'Auto-detect from text',
    detected: 'Detected',
    severity: 'Severity',
    location: 'Location',
    useGps: 'Use my location',
    tapMap: 'or tap the map to place the pin',
    photo: 'Photo (optional)',
    reporter: 'Your name / office',
    submit: 'Submit report',
    sending: 'Sending...',
    queued: 'Saved offline - will sync automatically.',
    sent: 'Report submitted. Thank you.',
    pending: 'Pending sync',
    syncNow: 'Sync now',
    recent: 'Recent open incidents',
    noLocation: 'Please set the location first.',
    failed: 'Rejected',
    remove: 'Remove',
  },
  hi: {
    navMap: 'मानचित्र',
    navDashboard: 'डैशबोर्ड',
    navReport: 'फ़ील्ड रिपोर्ट',
    reportTitle: 'फ़ील्ड घटना रिपोर्ट',
    reportSub: 'ऑफ़लाइन भी काम करता है - नेटवर्क लौटते ही रिपोर्ट अपने आप सिंक हो जाती हैं।',
    description: 'क्या हुआ?',
    descriptionHint: 'जैसे: मोड़ के पास भूस्खलन से सड़क बंद है',
    type: 'घटना का प्रकार',
    auto: 'टेक्स्ट से अपने आप पहचानें',
    detected: 'पहचाना गया',
    severity: 'गंभीरता',
    location: 'स्थान',
    useGps: 'मेरा स्थान उपयोग करें',
    tapMap: 'या पिन लगाने के लिए मानचित्र पर टैप करें',
    photo: 'फोटो (वैकल्पिक)',
    reporter: 'आपका नाम / कार्यालय',
    submit: 'रिपोर्ट भेजें',
    sending: 'भेजा जा रहा है...',
    queued: 'ऑफ़लाइन सहेजा गया - अपने आप सिंक होगा।',
    sent: 'रिपोर्ट भेज दी गई। धन्यवाद।',
    pending: 'सिंक बाकी',
    syncNow: 'अभी सिंक करें',
    recent: 'हाल की खुली घटनाएँ',
    noLocation: 'पहले स्थान चुनें।',
    failed: 'अस्वीकृत',
    remove: 'हटाएँ',
  },
  as: {
    navMap: 'মানচিত্ৰ',
    navDashboard: 'ডেছব’ৰ্ড',
    navReport: 'ক্ষেত্ৰ প্ৰতিবেদন',
    reportTitle: 'ক্ষেত্ৰ ঘটনা প্ৰতিবেদন',
    reportSub: 'অফলাইনতো কাম কৰে - নেটৱৰ্ক উভতি অহাৰ লগে লগে প্ৰতিবেদন নিজে নিজে ছিংক হয়।',
    description: 'কি হৈছিল?',
    descriptionHint: 'যেনে: মোৰৰ ওচৰত ভূমিস্খলনৰ বাবে পথ বন্ধ',
    type: 'ঘটনাৰ প্ৰকাৰ',
    auto: 'লিখনীৰ পৰা নিজে চিনাক্ত কৰক',
    detected: 'চিনাক্ত হ’ল',
    severity: 'গুৰুতৰতা',
    location: 'অৱস্থান',
    useGps: 'মোৰ অৱস্থান ব্যৱহাৰ কৰক',
    tapMap: 'বা পিন দিবলৈ মানচিত্ৰত টিপক',
    photo: 'ফটো (ঐচ্ছিক)',
    reporter: 'আপোনাৰ নাম / কাৰ্যালয়',
    submit: 'প্ৰতিবেদন দাখিল কৰক',
    sending: 'পঠিয়াই আছে...',
    queued: 'অফলাইনত সংৰক্ষণ কৰা হ’ল - নিজে নিজে ছিংক হ’ব।',
    sent: 'প্ৰতিবেদন দাখিল কৰা হ’ল। ধন্যবাদ।',
    pending: 'ছিংক বাকী',
    syncNow: 'এতিয়াই ছিংক কৰক',
    recent: 'শেহতীয়া মুকলি ঘটনা',
    noLocation: 'প্ৰথমে অৱস্থান ঠিক কৰক।',
    failed: 'অগ্ৰাহ্য',
    remove: 'আঁতৰাওক',
  },
  bn: {
    navMap: 'মানচিত্র',
    navDashboard: 'ড্যাশবোর্ড',
    navReport: 'মাঠ রিপোর্ট',
    reportTitle: 'মাঠ পর্যায়ের ঘটনার রিপোর্ট',
    reportSub: 'অফলাইনেও কাজ করে - নেটওয়ার্ক ফিরলেই রিপোর্ট নিজে থেকে সিঙ্ক হয়।',
    description: 'কী ঘটেছে?',
    descriptionHint: 'যেমন: বাঁকের কাছে ভূমিধসে রাস্তা বন্ধ',
    type: 'ঘটনার ধরন',
    auto: 'লেখা থেকে স্বয়ংক্রিয়ভাবে শনাক্ত করুন',
    detected: 'শনাক্ত হয়েছে',
    severity: 'তীব্রতা',
    location: 'অবস্থান',
    useGps: 'আমার অবস্থান ব্যবহার করুন',
    tapMap: 'অথবা পিন বসাতে মানচিত্রে ট্যাপ করুন',
    photo: 'ছবি (ঐচ্ছিক)',
    reporter: 'আপনার নাম / অফিস',
    submit: 'রিপোর্ট জমা দিন',
    sending: 'পাঠানো হচ্ছে...',
    queued: 'অফলাইনে সংরক্ষিত - নিজে থেকে সিঙ্ক হবে।',
    sent: 'রিপোর্ট জমা হয়েছে। ধন্যবাদ।',
    pending: 'সিঙ্ক বাকি',
    syncNow: 'এখনই সিঙ্ক করুন',
    recent: 'সাম্প্রতিক খোলা ঘটনা',
    noLocation: 'আগে অবস্থান ঠিক করুন।',
    failed: 'প্রত্যাখ্যাত',
    remove: 'সরান',
  },
};

export const INCIDENT_TYPES = ['landslide', 'flood', 'heavy_rain', 'road_damage', 'bridge_issue', 'traffic'];

const TYPE_NAMES = {
  en: { landslide: 'Landslide', flood: 'Flood', heavy_rain: 'Heavy rain', road_damage: 'Road damage', bridge_issue: 'Bridge issue', traffic: 'Traffic jam' },
  hi: { landslide: 'भूस्खलन', flood: 'बाढ़', heavy_rain: 'भारी बारिश', road_damage: 'सड़क क्षति', bridge_issue: 'पुल की समस्या', traffic: 'भारी जाम' },
  as: { landslide: 'ভূমিস্খলন', flood: 'বান', heavy_rain: 'প্ৰবল বৰষুণ', road_damage: 'পথৰ ক্ষতি', bridge_issue: 'দলঙৰ সমস্যা', traffic: 'যানজট' },
  bn: { landslide: 'ভূমিধস', flood: 'বন্যা', heavy_rain: 'ভারী বৃষ্টি', road_damage: 'রাস্তার ক্ষতি', bridge_issue: 'সেতুর সমস্যা', traffic: 'যানজট' },
};

const SEVERITY_NAMES = {
  en: ['Minor', 'Low', 'Moderate', 'Severe', 'Road blocked'],
  hi: ['मामूली', 'कम', 'मध्यम', 'गंभीर', 'सड़क बंद'],
  as: ['সামান্য', 'কম', 'মধ্যম', 'গুৰুতৰ', 'পথ বন্ধ'],
  bn: ['সামান্য', 'কম', 'মাঝারি', 'গুরুতর', 'রাস্তা বন্ধ'],
};

export function makeT(lang) {
  const table = UI[lang] || UI.en;
  return {
    t: (key) => table[key] || UI.en[key] || key,
    typeName: (type) => (TYPE_NAMES[lang] || TYPE_NAMES.en)[type] || type,
    severityName: (level) => (SEVERITY_NAMES[lang] || SEVERITY_NAMES.en)[level - 1] || String(level),
  };
}

function readLang() {
  try {
    const saved = window.localStorage.getItem('ner_lang');
    return saved && LANGS[saved] ? saved : 'en';
  } catch (e) {
    return 'en';
  }
}

export function useLanguage() {
  const [lang, setLangState] = useState(readLang);
  const setLang = useCallback((value) => {
    setLangState(value);
    try {
      window.localStorage.setItem('ner_lang', value);
    } catch (e) {
      /* storage unavailable */
    }
  }, []);
  return [lang, setLang];
}
