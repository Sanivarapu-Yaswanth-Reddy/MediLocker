"""Languages (version 5.0): English and Hindi (हिन्दी) for the patient's MediLocker journey.

Templates write {{ _("English text") }}; with Hindi chosen, the Hindi text from HI is shown, and any
text not in HI simply stays in English. The choice is a cookie ("lang"), set by the switch in the
footer. Hospital staff pages stay in English. No Flask here except what the caller passes in.
"""
LANGS = {"en": "English", "hi": "हिन्दी"}

HI = {
    # menu, footer, banners
    "Dashboard": "डैशबोर्ड", "Results": "जाँच के नतीजे", "History": "इतिहास", "Lifestyle": "जीवनशैली", "My record": "मेरा रिकॉर्ड",
    "MediLocker": "मेडीलॉकर", "Check-ups": "जाँचें", "Guidance": "सलाह", "Alerts": "चेतावनियाँ", "Family": "परिवार",
    "Log out": "लॉग आउट", "Privacy notice": "गोपनीयता सूचना", "Your data rights": "आपके डेटा अधिकार", "Switch to me": "मेरे रिकॉर्ड पर जाएँ",
    "MediLocker shows general information based on typical reference ranges, which differ between labs. It is not a diagnosis or medical advice. Always discuss your results with a doctor.":
        "मेडीलॉकर सामान्य संदर्भ सीमाओं पर आधारित सामान्य जानकारी दिखाता है, जो अलग-अलग लैब में अलग हो सकती हैं। "
        "यह निदान या चिकित्सा सलाह नहीं है। अपने नतीजों के बारे में हमेशा डॉक्टर से बात करें।",
    "Approve or refuse →": "स्वीकार या अस्वीकार करें →", "See who and why →": "किसने और क्यों देखा →",
    # log in, sign-in code
    "Welcome back": "फिर से स्वागत है", "Log in to see your results, trends and guidance.": "अपने नतीजे, रुझान और सलाह देखने के लिए लॉग इन करें।",
    "Username": "यूज़रनेम", "Password": "पासवर्ड", "Show": "दिखाएँ", "Log in": "लॉग इन", "Forgot password?": "पासवर्ड भूल गए?",
    "No account?": "खाता नहीं है?", "Create one": "नया बनाएँ", "Forgot your password?": "पासवर्ड भूल गए?",
    "Reset it with your recovery code": "रिकवरी कोड से नया पासवर्ड बनाएँ",
    "Enter your sign-in code": "अपना साइन-इन कोड डालें", "Code": "कोड", "Continue": "आगे बढ़ें",
    "Email me a code instead": "इसके बजाय मुझे ईमेल पर कोड भेजें", "Start again": "फिर से शुरू करें",
    "I have read the privacy notice and agree to it.": "मैंने गोपनीयता सूचना पढ़ ली है और मैं इससे सहमत हूँ।",
    "privacy notice": "गोपनीयता सूचना",
    # registration
    "Create your account": "अपना खाता बनाएँ", "Full name": "पूरा नाम", "Date of birth": "जन्म तिथि", "Gender": "लिंग",
    "Activity level": "गतिविधि का स्तर", "Repeat password": "पासवर्ड दोबारा लिखें", "Create account": "खाता बनाएँ",
    "Already have an account?": "पहले से खाता है?", "At least 8 characters, with a letter and a number.": "कम से कम 8 अक्षर, जिनमें एक अक्षर और एक अंक हो।",
    "Choose…": "चुनें…", "cm, optional": "सेमी, वैकल्पिक", "kg, optional": "किग्रा, वैकल्पिक", "Height": "लंबाई", "Weight": "वज़न",
    "Your date of birth and gender pick the right reference range for each test. Adults (18+) only.":
        "आपकी जन्म तिथि और लिंग से हर जाँच की सही संदर्भ सीमा चुनी जाती है। केवल वयस्क (18+)।",
    'Some tests have different ranges for men and women. "Other" uses the combined range.':
        'कुछ जाँचों की सीमाएँ पुरुषों और महिलाओं के लिए अलग होती हैं। "Other" (अन्य) चुनने पर मिली-जुली सीमा ली जाती है।',
    "3–30 characters: letters, numbers, . _ -": "3–30 अक्षर: अक्षर, अंक, . _ -",
    # MediLocker page
    "Show your MediLocker number or card at a hospital. Staff can only open your record after you (or a guardian) approve, only the parts you approve, and only for a limited time. Every look is listed below.":
        "अस्पताल में अपना मेडीलॉकर नंबर या कार्ड दिखाएँ। आपके (या अभिभावक के) स्वीकार करने के बाद ही कर्मचारी आपका रिकॉर्ड खोल सकते हैं, "
        "केवल वही हिस्से जो आप स्वीकार करें, और केवल सीमित समय के लिए। हर बार देखे जाने की जानकारी नीचे दी गई है।",
    "Print my card": "मेरा कार्ड प्रिंट करें", "Share with a doctor or carer": "डॉक्टर या देखभाल करने वाले से साझा करें",
    "Documents": "दस्तावेज़", "Your MediLocker number": "आपका मेडीलॉकर नंबर", "Copy": "कॉपी करें", "Save": "सहेजें",
    "Waiting for your answer": "आपके जवाब का इंतज़ार", "Approve": "स्वीकार करें", "Refuse": "अस्वीकार करें",
    "Open access now": "अभी खुली पहुँच", "End access now": "पहुँच अभी बंद करें", "Hospital records": "अस्पताल के रिकॉर्ड",
    "History you or a guardian told a hospital": "आपने या अभिभावक ने अस्पताल को जो बताया", "Guardians": "अभिभावक",
    "People you look after": "जिनकी आप देखभाल करते हैं", "Who opened your record": "आपका रिकॉर्ड किसने खोला",
    "also show records I marked private": "निजी चिह्नित रिकॉर्ड भी दिखाएँ",
    "Card with blood group and allergies": "ब्लड ग्रुप और एलर्जी के साथ कार्ड",
    # data rights
    "What you agreed to": "आपने किन बातों की सहमति दी", "Switch MediLocker off": "मेडीलॉकर बंद करें",
    "Switch MediLocker on": "मेडीलॉकर चालू करें", "Get a copy, correct, delete": "प्रति पाएँ, सुधारें, हटाएँ", "Nominee": "नामांकित व्यक्ति",
    "Complain (grievance)": "शिकायत करें", "Send": "भेजें", "Your grievances": "आपकी शिकायतें", "What is it about?": "यह किस बारे में है?",
    "Describe the problem": "समस्या बताइए", "No nominee": "कोई नामांकित व्यक्ति नहीं",
    # language switch
    "Language": "भाषा",
    # design 6.0: navigation, Today, More
    "Main": "मुख्य", "Today": "आज", "Health": "स्वास्थ्य", "Help": "सहायता", "More": "और",
    "Profile and settings": "प्रोफ़ाइल और सेटिंग्स", "Conditions and medicines": "बीमारियाँ और दवाइयाँ", "Conditions, medicines": "बीमारियाँ, दवाइयाँ",
    "Medicine chart": "दवा चार्ट", "Share with a doctor": "डॉक्टर से साझा करें",
    "Good morning": "सुप्रभात", "Good afternoon": "नमस्कार", "Good evening": "शुभ संध्या",
    "Add lab report": "लैब रिपोर्ट जोड़ें", "Read a report": "रिपोर्ट पढ़ें",
    "Add one result": "एक नतीजा जोड़ें", "Log today": "आज का हाल लिखें", "Needs attention": "ध्यान देने योग्य",
    "Coming up": "आगे आने वाली जाँचें", "Today's medicines": "आज की दवाइयाँ",
    "Your latest result for each test": "हर जाँच का आपका सबसे नया नतीजा", "All results": "सभी नतीजे",
    "Everything else in MediLocker.": "मेडीलॉकर में बाकी सब कुछ।",
    "Sharing and family": "साझा करना और परिवार", "Account and privacy": "खाता और गोपनीयता",
    "Two-step sign-in": "दो-चरण साइन-इन", "Import from a phone app": "फ़ोन ऐप से डेटा लाएँ",
    "Charts of each test over time": "हर जाँच का समय के साथ चार्ट", "Sleep, steps, weight and more": "नींद, कदम, वज़न और भी",
    "Screenings, vaccines and heart risk": "जाँचें, टीके और दिल का जोखिम", "What your results mean": "आपके नतीजों का मतलब",
    "Results outside the range": "सीमा से बाहर के नतीजे", "Prescriptions, discharge papers, scans": "पर्चे, डिस्चार्ज पेपर, स्कैन",
    "A weekly chart to print": "प्रिंट करने के लिए साप्ताहिक चार्ट", "Apple Health or a CSV file": "Apple Health या CSV फ़ाइल",
    "One page to take to your doctor": "डॉक्टर के पास ले जाने के लिए एक पेज",
    "A read-only link for a set time": "तय समय के लिए केवल देखने वाला लिंक", "Your children's records": "आपके बच्चों के रिकॉर्ड",
    "Details, password, email": "जानकारी, पासवर्ड, ईमेल", "A code from your phone as well": "फ़ोन से एक कोड भी",
    "Consent, download, delete, complain": "सहमति, डाउनलोड, हटाना, शिकायत",
    # Today hero (placeholders in braces are filled in after translation)
    "in range": "सीमा में", "today": "आज", "yesterday": "कल",
    "{n} results need a look": "{n} नतीजों पर ध्यान दें", "1 result needs a look": "1 नतीजे पर ध्यान दें",
    "{a} of your {t} latest results are in range.": "आपके {t} सबसे नए नतीजों में से {a} सीमा में हैं।",
    "{a} of your {t} latest results are in range, {b} borderline.":
        "आपके {t} सबसे नए नतीजों में से {a} सीमा में हैं, {b} सीमा के पास हैं।",
    "The ones to look at are just below.": "जिन पर ध्यान देना है, वे ठीक नीचे हैं।",
    "All {t} latest results are in range": "सभी {t} सबसे नए नतीजे सीमा में हैं",
    "Nothing needs your attention. Keep adding new reports as you get them.":
        "अभी किसी बात पर ध्यान देने की ज़रूरत नहीं। नई रिपोर्ट मिलते ही जोड़ते रहें।",
    "Newest result: {ago} · {n} results saved": "सबसे नया नतीजा: {ago} · {n} नतीजे सहेजे गए",
    "Newest result: {ago} · 1 result saved": "सबसे नया नतीजा: {ago} · 1 नतीजा सहेजा गया",
    "All tests from one report": "एक रिपोर्ट की सभी जाँचें", "From a PDF or FHIR file": "PDF या FHIR फ़ाइल से",
    "Like blood pressure 120/80": "जैसे ब्लड प्रेशर 120/80", "Sleep, steps, weight": "नींद, कदम, वज़न",
    "This is a demo. Please don't enter real health information. Try it with demo_ravi / Demo1234.":
        "यह एक डेमो है। कृपया असली स्वास्थ्य जानकारी न डालें। demo_ravi / Demo1234 से आज़माएँ।",
    "{n} open": "{n} खुले", "{n} open alerts": "{n} खुली चेतावनियाँ", "Dismiss": "बंद करें",
}


def translate(text, lang):
    return HI.get(text, text) if lang == "hi" else text
