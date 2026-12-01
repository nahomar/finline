"""Words shown to people, in their language, and dates in the Ethiopian calendar.

English is complete. Amharic is a DRAFT and must be corrected by a native speaker before
any real person sees it. Afaan Oromoo, Tigrinya and Somali are not written yet: they fall
back to English, and `missing()` lists what each still needs.
"""
from __future__ import annotations

import math
from datetime import date

# ---- how much fits on a basic phone ----------------------------------------------------------
# Phones send Latin text in the GSM 7-bit alphabet. Ge'ez script (Amharic, Tigrinya) is not in it,
# so the whole message switches to UCS-2, two bytes a character, and less fits:
#   phone-menu screen (USSD, 160 bytes): 182 Latin characters, about 80 in Ge'ez
#   text message (SMS): 160 Latin characters, 70 in Ge'ez; longer ones are sent in parts of 153 or 67
# One Ge'ez letter, even in a lender's name, switches the whole screen. Confirm the operator's exact
# limits with Ethio Telecom and Safaricom before going live.
_GSM7 = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡"
            "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
SCREEN_LATIN, SCREEN_OTHER = 182, 80


def is_gsm7(text: str) -> bool:
    return all(c in _GSM7 for c in text)


def screen_limit(text: str) -> int:
    return SCREEN_LATIN if is_gsm7(text) else SCREEN_OTHER


def sms_parts(text: str) -> int:
    """How many text messages this takes (each part costs the sender)."""
    if is_gsm7(text):
        return 1 if len(text) <= 160 else math.ceil(len(text) / 153)
    return 1 if len(text) <= 70 else math.ceil(len(text) / 67)


def fit_screen(key: str, lang: str, shorten: tuple[str, ...] = ("purpose", "lender"), **values) -> str:
    """The text for one menu screen, with the named values cut short (ending in "...", which every
    phone alphabet has) until it fits."""
    text = t(key, lang, **values)
    for name in shorten:
        full = str(values.get(name, ""))
        keep = len(full)
        while len(text) > screen_limit(text) and keep > 4:
            keep -= 1
            values[name] = full[:keep].rstrip() + "..."
            text = t(key, lang, **values)
    return text

LANGUAGES = {"en": "English", "am": "አማርኛ", "om": "Afaan Oromoo", "ti": "ትግርኛ", "so": "Soomaali"}

# The product's name, in one place. To rename the product, change it here, then the two lines
# in web/index.html (<title> and <h1>) and the docs. Text shown to people says "repayment record".
PRODUCT = {"en": "FINline", "am": "ፊንላይን"}

TEXT: dict[str, dict[str, str]] = {
    "menu.title": dict(PRODUCT),
    "menu.no_request": {
        "en": "No lender is asking to see your record.\n8. Fraud alert\n9. Lock my record\n0. Unlock my record",
        "am": "ምንም አበዳሪ አልጠየቀም።\n8. የማጭበርበር ማንቂያ\n9. መዝገቤን ቆልፍ\n0. መዝገቤን ክፈት"},
    "menu.ask": {
        "en": "{lender} asks to see your repayment record for: {purpose}.\n1. Agree\n2. Refuse\n9. Lock my record",
        "am": "{lender} መዝገብዎን ለማየት ይጠይቃል። ምክንያት፦ {purpose}\n1. እስማማለሁ\n2. አልስማማም\n9. ቆልፍ"},
    "menu.ask_repeat": {
        "en": "{lender} asks to see your record before each new loan, for {months} months.\n1. Agree\n2. Refuse\n9. Lock my record",
        "am": "{lender} ለ{months} ወራት ከእያንዳንዱ አዲስ ብድር በፊት መዝገብዎን ለማየት ይጠይቃል።\n1. እስማማለሁ\n2. አልስማማም\n9. ቆልፍ"},
    "menu.enter_code": {"en": "Enter the 6-digit code sent to you by Fayda", "am": "ከፋይዳ የተላከልዎትን ባለ 6 አሃዝ ኮድ ያስገቡ"},
    "menu.agreed": {"en": "Agreed. {lender} can see your record until {date}.",
                    "am": "ተስማምተዋል። {lender} እስከ {date} ድረስ መዝገብዎን ማየት ይችላል።"},
    "menu.refused": {"en": "Refused. The lender will not see your record.", "am": "አልተስማሙም። አበዳሪው መዝገብዎን አያይም።"},
    "menu.locked": {"en": "Your record is locked. No lender can ask to see it until you unlock it.",
                    "am": "መዝገብዎ ተቆልፏል። እስኪከፍቱት ድረስ ማንም አበዳሪ ለማየት መጠየቅ አይችልም።"},
    "menu.unlock_wait": {"en": "Your record will unlock on {when}. To keep it locked, choose 9 before then.",
                         "am": "መዝገብዎ {when} ይከፈታል። እንደተቆለፈ እንዲቆይ ከዚያ በፊት 9 ይምረጡ።"},
    "menu.ask_alerts": {"en": "{lender} asks to be told for {months} months if you fall behind with another lender. "
                              "Saying no does not affect your loan.\n1. Agree\n2. Refuse",
                        "am": "{lender} ለ{months} ወር በሌላ ብድር ቢዘገዩ ማወቅ ይፈልጋል። እምቢ ቢሉ ብድርዎ አይነካም።\n1. እስማማለሁ\n2. አልስማማም"},
    "menu.consents_option": {"en": "6. My consents", "am": "6. ፈቃዶቼ"},
    "menu.withdraw_pick": {"en": "These lenders may see your record. Choose one to withdraw:", "am": "መዝገብዎን ማየት የሚችሉ። ለማንሳት ይምረጡ፦"},
    "menu.withdraw_confirm": {"en": "Withdraw the consent you gave {lender}? It can no longer look at your record.\n1. Withdraw\n2. Keep it",
                              "am": "ለ{lender} የሰጡትን ፈቃድ ያንሱ? ከእንግዲህ መዝገብዎን ማየት አይችልም።\n1. አንሳ\n2. ይቆይ"},
    "menu.withdrawn": {"en": "Withdrawn. {lender} can no longer see your record.", "am": "ተነስቷል። {lender} ከእንግዲህ መዝገብዎን ማየት አይችልም።"},
    "menu.kept": {"en": "Nothing was changed.", "am": "ምንም አልተቀየረም።"},
    "menu.no_consents": {"en": "No lender may see your record now.", "am": "አሁን መዝገብዎን ማየት የሚችል አበዳሪ የለም።"},
    "menu.language_option": {"en": "7. Language", "am": "7. ቋንቋ"},
    "menu.language_saved": {"en": "Your language is saved.", "am": "ቋንቋዎ ተቀምጧል።"},
    "menu.not_locked": {"en": "Your record is not locked.", "am": "መዝገብዎ አልተቆለፈም።"},
    "menu.too_many": {"en": "Too many codes were asked for. Please try again in an hour.",
                      "am": "ብዙ ኮዶች ተጠይቀዋል። እባክዎ ከአንድ ሰዓት በኋላ እንደገና ይሞክሩ።"},
    "menu.alert_set": {"en": "A fraud alert is on for one year. Lenders will be told to make sure it is really you.",
                       "am": "ለአንድ ዓመት የማጭበርበር ማስጠንቀቂያ በርቷል። አበዳሪዎች በእርግጥ እርስዎ መሆንዎን እንዲያረጋግጡ ይነገራቸዋል።"},
    "menu.none_pending": {"en": "No lender is asking to see your record.", "am": "መዝገብዎን ለማየት የጠየቀ አበዳሪ የለም።"},
    "menu.bad_choice": {"en": "Choice not recognised.", "am": "ምርጫው አልታወቀም።"},
    "menu.bad_code": {"en": "The code did not match.", "am": "ኮዱ አልተዛመደም።"},
    "menu.try_later": {"en": "The Fayda check is not answering. Please try again later.",
                       "am": "የፋይዳ ማረጋገጫ አሁን አይመልስም። እባክዎ ቆይተው እንደገና ይሞክሩ።"},
    "menu.no_match": {"en": "We could not match this phone to a Fayda number.", "am": "ይህን ስልክ ከፋይዳ ቁጥር ጋር ማዛመድ አልቻልንም።"},
    "message.consent": {
        "en": ("{lender} asks to see your repayment record for {days} days. Reason: {purpose}. "
               "It will also check whether this phone is shared with other people. "
               "To agree, dial the menu and choose 1. Code: {code}. "
               "Never tell this code to anyone who calls you. Bank staff will never call to ask for it."),
        "am": ("{lender} የብድር ክፍያ ታሪክዎን ለ{days} ቀን ለማየት ይጠይቃል። ምክንያት፦ {purpose}። "
               "ይህ ስልክ ከሌሎች ሰዎች ጋር የሚጋራ መሆኑንም ያረጋግጣል። "
               "ለመስማማት ሜኑውን ደውለው 1ን ይምረጡ። ኮድ፦ {code}። "
               "ይህን ኮድ ለሚደውልልዎ ለማንም ሰው አይንገሩ። የባንክ ሠራተኞች ደውለው ኮድ አይጠይቁም።")},
    "tip.start": {"en": "Take one small loan from a connected lender and repay it on time. That starts your record.",
                  "am": "ከተገናኘ አበዳሪ አንድ አነስተኛ ብድር ወስደው በጊዜው ይክፈሉ። መዝገብዎ በዚህ ይጀምራል።"},
    "tip.overdue": {"en": "Pay the overdue amount first. An unpaid late payment lowers the score more than anything else.",
                    "am": "በመጀመሪያ ያለፈበትን ክፍያ ይክፈሉ። ያልተከፈለ የዘገየ ክፍያ ውጤትዎን ከሁሉ በላይ ይቀንሳል።"},
    "tip.many_open": {"en": "Finish one loan before taking another. Several open loans at once lower the score.",
                      "am": "ሌላ ብድር ከመውሰድዎ በፊት አንዱን ይጨርሱ። በአንድ ጊዜ ብዙ ብድር መያዝ ውጤትዎን ይቀንሳል።"},
    "tip.on_time": {"en": "Pay on or before the due date. Your most recent loans count the most.",
                    "am": "በመክፈያው ቀን ወይም ከዚያ በፊት ይክፈሉ። የቅርብ ጊዜ ብድሮችዎ በጣም ይቆጠራሉ።"},
    "tip.more_loans": {"en": "Each loan repaid in full adds to your record. The first few matter most.",
                       "am": "ሙሉ በሙሉ የተከፈለ እያንዳንዱ ብድር መዝገብዎን ያሳድጋል። የመጀመሪያዎቹ በጣም አስፈላጊ ናቸው።"},
    "tip.old": {"en": "Your record is more than a year old. A recent loan repaid on time refreshes it.",
                "am": "መዝገብዎ ከአንድ ዓመት በላይ ሆኖታል። በጊዜው የተከፈለ አዲስ ብድር ያድሰዋል።"},
    "tip.good": {"en": "Keep paying on time. Your record is in good shape.", "am": "በጊዜው መክፈልዎን ይቀጥሉ። መዝገብዎ ጥሩ ነው።"},
    # Sent when a lender refuses after using FINline (as US law requires of lenders there).
    "notice.refused": {
        "en": ("{lender} did not approve your loan application. The lender's own staff decided. "
               "Your repayment record was used and may be one of the reasons. What lowered your score: {reasons}. "
               "You can see your record for free, see who has looked, and dispute any entry that is wrong. "
               "You can also ask for a person at the lender to look at the decision again."),
        "am": ("{lender} የብድር ማመልከቻዎን አልተቀበለም። ውሳኔውን የሰጡት የአበዳሪው ሠራተኞች ናቸው። "
               "የብድር ክፍያ ታሪክዎ ጥቅም ላይ ውሏል፤ ከምክንያቶቹ አንዱ ሊሆን ይችላል። ውጤትዎን የቀነሱት፦ {reasons}። "
               "መዝገብዎን በነጻ ማየት፣ ማን እንዳየው ማወቅ እና የተሳሳተ መረጃ ካለ መቃወም ይችላሉ። "
               "ውሳኔውን የአበዳሪው ሠራተኛ በድጋሚ እንዲያየው መጠየቅም ይችላሉ።")},
    "notice.refused_clean": {
        "en": ("{lender} did not approve your loan application. The lender's own staff decided. "
               "Your repayment record was used, but nothing in it lowered your score. "
               "You can see your record for free, see who has looked, and dispute any entry that is wrong. "
               "You can also ask for a person at the lender to look at the decision again."),
        "am": ("{lender} የብድር ማመልከቻዎን አልተቀበለም። ውሳኔውን የሰጡት የአበዳሪው ሠራተኞች ናቸው። "
               "የብድር ክፍያ ታሪክዎ ጥቅም ላይ ውሏል፤ ነገር ግን በውስጡ ውጤትዎን የቀነሰ ነገር የለም። "
               "መዝገብዎን በነጻ ማየት፣ ማን እንዳየው ማወቅ እና የተሳሳተ መረጃ ካለ መቃወም ይችላሉ። "
               "ውሳኔውን የአበዳሪው ሠራተኛ በድጋሚ እንዲያየው መጠየቅም ይችላሉ።")},
    # One plain phrase per score reason code (both models), for notices, the app and Tibeb.
    "reason.REPAID_LOANS": {"en": "Few loans repaid in full so far", "am": "እስካሁን ሙሉ በሙሉ የተከፈሉ ብድሮች ጥቂት ናቸው"},
    "reason.LOANS_REPAID": {"en": "Few loans repaid in full so far", "am": "እስካሁን ሙሉ በሙሉ የተከፈሉ ብድሮች ጥቂት ናቸው"},
    "reason.ON_TIME_SHARE": {"en": "Payments were not always on time", "am": "ክፍያዎች ሁልጊዜ በጊዜው አልተፈጸሙም"},
    "reason.LONGEST_DELAY": {"en": "A payment was very late, or a loan was not repaid as agreed",
                             "am": "አንድ ክፍያ በጣም ዘግይቷል ወይም ብድር እንደተስማሙበት አልተከፈለም"},
    "reason.LONGEST_DELAY_DAYS": {"en": "A payment was very late, or a loan was not repaid as agreed",
                                  "am": "አንድ ክፍያ በጣም ዘግይቷል ወይም ብድር እንደተስማሙበት አልተከፈለም"},
    "reason.LAST_LOAN_DELAY_DAYS": {"en": "The most recent loan was paid late", "am": "የቅርብ ጊዜው ብድር ዘግይቶ ተከፍሏል"},
    "reason.RECENT_AVG_DELAY_DAYS": {"en": "Recent loans were paid late", "am": "የቅርብ ጊዜ ብድሮች ዘግይተው ተከፍለዋል"},
    "reason.RECENCY": {"en": "No recent borrowing or repayment", "am": "በቅርብ ጊዜ የተወሰደ ወይም የተከፈለ ብድር የለም"},
    "reason.DAYS_SINCE_LAST_ACTIVITY": {"en": "No recent borrowing or repayment", "am": "በቅርብ ጊዜ የተወሰደ ወይም የተከፈለ ብድር የለም"},
    "reason.OPEN_LOANS": {"en": "Several loans open at the same time", "am": "በአንድ ጊዜ ብዙ ብድሮች ክፍት ናቸው"},
    "reason.CURRENTLY_OVERDUE": {"en": "A payment is overdue now", "am": "አሁን ጊዜው ያለፈበት ክፍያ አለ"},
    "reason.LARGEST_LOAN_REPAID": {"en": "Only small loans repaid so far", "am": "እስካሁን የተከፈሉት አነስተኛ ብድሮች ብቻ ናቸው"},
    # The score's reasons in full, with their numbers (the English is what lenders see).
    "why.repaid_one": {"en": "{n} loan repaid in full", "am": "{n} ብድር ሙሉ በሙሉ ተከፍሏል"},
    "why.repaid_many": {"en": "{n} loans repaid in full", "am": "{n} ብድሮች ሙሉ በሙሉ ተከፍለዋል"},
    "why.on_time": {"en": "{pct}% of payments made on time", "am": "ከክፍያዎቹ {pct}% በጊዜው ተፈጽመዋል"},
    "why.no_long_delay": {"en": "No payment more than a week late", "am": "ከአንድ ሳምንት በላይ የዘገየ ክፍያ የለም"},
    "why.longest_delay": {"en": "Longest delay was {days} days", "am": "ረጅሙ መዘግየት {days} ቀን ነበር"},
    "why.status_restructured": {"en": "A loan was restructured because the schedule could not be kept",
                                "am": "የመክፈያ ጊዜው ስላልተጠበቀ አንድ ብድር እንደገና ተዋቅሯል"},
    "why.status_settled": {"en": "A loan was settled for less than was owed", "am": "አንድ ብድር ከዕዳው ባነሰ ክፍያ ተዘግቷል"},
    "why.status_in_collection": {"en": "A loan was passed to collections", "am": "አንድ ብድር ለዕዳ አሰባሳቢ ተላልፏል"},
    "why.status_written_off": {"en": "A loan was written off by the lender", "am": "አበዳሪው አንድ ብድር እንደማይመለስ ቆጥሮ ሰርዞታል"},
    "why.recent": {"en": "Borrowed or repaid within the last six months", "am": "ባለፉት ስድስት ወራት ውስጥ ተበድረዋል ወይም ከፍለዋል"},
    "why.mid": {"en": "Last activity was six to twelve months ago", "am": "የመጨረሻው እንቅስቃሴ ከስድስት እስከ አሥራ ሁለት ወራት በፊት ነበር"},
    "why.old": {"en": "Last activity was more than a year ago", "am": "የመጨረሻው እንቅስቃሴ ከአንድ ዓመት በፊት ነበር"},
    "why.one_open": {"en": "No more than one loan open now", "am": "አሁን ክፍት የሆነ ብድር ከአንድ አይበልጥም"},
    "why.many_open": {"en": "{n} loans open at the same time", "am": "በአንድ ጊዜ {n} ብድሮች ክፍት ናቸው"},
    "why.nothing_overdue": {"en": "Nothing overdue now", "am": "አሁን ጊዜው ያለፈበት ክፍያ የለም"},
    "why.overdue": {"en": "A payment is {days} days overdue now", "am": "አንድ ክፍያ ከተወሰነለት ቀን {days} ቀን አልፎታል"},
    "why.last_on_time": {"en": "Most recent loan was paid on time", "am": "የቅርብ ጊዜው ብድር በጊዜው ተከፍሏል"},
    "why.last_late": {"en": "Most recent loan was {days} days late", "am": "የቅርብ ጊዜው ብድር {days} ቀን ዘግይቷል"},
    "why.recent_on_time": {"en": "Recent loans were paid on time", "am": "የቅርብ ጊዜ ብድሮች በጊዜው ተከፍለዋል"},
    "why.recent_late": {"en": "Recent loans were {days} days late on average", "am": "የቅርብ ጊዜ ብድሮች በአማካይ {days} ቀን ዘግይተዋል"},
    "why.last_activity": {"en": "Last borrowed or repaid {days} days ago", "am": "ለመጨረሻ ጊዜ የተበደሩት ወይም የከፈሉት ከ{days} ቀን በፊት ነው"},
    "why.largest_repaid": {"en": "Largest loan repaid in full: {amount}", "am": "ሙሉ በሙሉ የተከፈለው ትልቁ ብድር፦ {amount} ብር"},
    "band.strong": {"en": "strong", "am": "ጠንካራ"},
    "band.fair": {"en": "fair", "am": "መካከለኛ"},
    "band.weak": {"en": "weak", "am": "ደካማ"},
    "status.normal": {"en": "as agreed", "am": "እንደተስማሙበት"},
    "status.restructured": {"en": "restructured", "am": "እንደገና የተዋቀረ"},
    "status.settled": {"en": "settled for less", "am": "በቅናሽ የተዘጋ"},
    "status.written_off": {"en": "written off", "am": "የተሰረዘ"},
    "status.in_collection": {"en": "in collections", "am": "ለአሰባሳቢ የተላለፈ"},
    # Labels on the person's own page (web/me.html), fetched from GET /v1/labels?page=me
    "me.tag": {"en": "Demo: every person and loan here is made up", "am": "ማሳያ፦ እዚህ ያሉት ሰዎችና ብድሮች በሙሉ ምናባዊ ናቸው"},
    "me.title": {"en": "My repayment record", "am": "የብድር ክፍያ ታሪኬ"},
    "me.lead": {"en": "What a person sees for free: their score and reasons, how to improve it, who has looked, and a lock.",
                "am": "አንድ ሰው በነጻ የሚያየው፦ ውጤቱና ምክንያቶቹ፣ እንዴት ማሻሻል እንደሚችል፣ ማን እንዳየው እና መቆለፊያ።"},
    "me.who": {"en": "Person (Fayda number)", "am": "ሰው (የፋይዳ ቁጥር)"},
    "me.lang": {"en": "Language", "am": "ቋንቋ"},
    "me.open": {"en": "Open with a Fayda check", "am": "በፋይዳ ማረጋገጫ ክፈት"},
    "me.score": {"en": "Score {score} out of 100", "am": "ውጤት ከ100 {score}"},
    "me.no_history": {"en": "There is not enough repayment history to score yet. One small loan repaid on time starts your record.",
                      "am": "ውጤት ለመስጠት በቂ የክፍያ ታሪክ ገና የለም። በጊዜው የተከፈለ አንድ አነስተኛ ብድር መዝገብዎን ይጀምራል።"},
    "me.tips": {"en": "How to improve", "am": "ውጤትዎን ለማሻሻል"},
    "me.loans": {"en": "My loans", "am": "የእኔ ብድሮች"},
    "me.col_lender": {"en": "Lender", "am": "አበዳሪ"},
    "me.col_loan": {"en": "Loan", "am": "ብድር"},
    "me.col_amount": {"en": "Amount", "am": "መጠን"},
    "me.col_opened": {"en": "Opened", "am": "የተሰጠበት ቀን"},
    "me.col_payments": {"en": "Payments", "am": "ክፍያዎች"},
    "me.col_status": {"en": "Status", "am": "ሁኔታ"},
    "me.paid_of": {"en": "{paid} of {total} paid", "am": "ከ{total} {paid} ተከፍሏል"},
    "me.looked": {"en": "Who has looked", "am": "መዝገቤን ያየ"},
    "me.looked_for": {"en": "looked, for: {purpose}", "am": "አይቷል፤ ምክንያት፦ {purpose}"},
    "me.was_refused": {"en": "asked without a valid consent and was refused", "am": "ያለ ትክክለኛ ፈቃድ ጠይቆ ተከልክሏል"},
    "me.none": {"en": "Nobody has looked at this record.", "am": "መዝገብዎን ያየ የለም።"},
    "me.decisions": {"en": "Decisions after a check", "am": "ከምርመራ በኋላ የተሰጡ ውሳኔዎች"},
    "me.approved": {"en": "approved the application", "am": "ማመልከቻውን ተቀብሏል"},
    "me.refused": {"en": "refused. What lowered the score: {reasons}", "am": "አልተቀበለም። ውጤቱን የቀነሱት፦ {reasons}"},
    "me.refused_clean": {"en": "refused. Nothing in the record lowered the score.", "am": "አልተቀበለም። በመዝገቡ ውስጥ ውጤቱን የቀነሰ ነገር የለም።"},
    "me.lock": {"en": "Lock my record", "am": "መዝገቤን ቆልፍ"},
    "me.consents": {"en": "Who may see my record", "am": "መዝገቤን እንዲያይ የተፈቀደለት"},
    "me.consent_line": {"en": "{lender}, for: {purpose}. Until {until}.", "am": "{lender}፣ ምክንያት፦ {purpose}። እስከ {until}።"},
    "me.scope": {"en": "Loans from the last {months} months. Up to {checks} checks.",
                 "am": "ባለፉት {months} ወራት የነበሩ ብድሮች። እስከ {checks} ጊዜ ብቻ።"},
    "me.scope_alerts": {"en": "Loans from the last {months} months. Yes/no alerts, at most once a day.",
                        "am": "ባለፉት {months} ወራት የነበሩ ብድሮች። አዎ/አይደለም ማስጠንቀቂያ ብቻ፣ በቀን ቢበዛ አንድ ጊዜ።"},
    "me.scope_identity": {"en": "Details from Fayda: {fields}.", "am": "ከፋይዳ የሚሰጡ መረጃዎች፦ {fields}።"},
    "me.scope_repeat": {"en": "Loans from the last {months} months. Before each new loan, at most 4 times in 30 days. "
                              "Locking your record stops it at once.",
                        "am": "ባለፉት {months} ወራት የነበሩ ብድሮች። ከእያንዳንዱ አዲስ ብድር በፊት፣ በ30 ቀን ቢበዛ 4 ጊዜ። "
                              "መዝገብዎን ቢቆልፉ ወዲያው ይቆማል።"},
    "message.consent_repeat": {"en": "It lets them look before each new loan, at most 4 times in 30 days. To stop it at "
                                     "any time, lock your record from the menu (9) or withdraw it in the app.",
                               "am": "ከእያንዳንዱ አዲስ ብድር በፊት፣ በ30 ቀን ቢበዛ 4 ጊዜ እንዲያዩ ይፈቅዳል። በማንኛውም ጊዜ ለማቆም "
                                     "ከሜኑው መዝገብዎን ይቆልፉ (9) ወይም በመተግበሪያው ፈቃዱን ያንሱ።"},
    "me.identity_given": {"en": "received your details from Fayda: {fields}", "am": "ከፋይዳ መረጃዎን ተቀብሏል፦ {fields}"},
    "message.consent_scope": {"en": "It covers your loans from the last {months} months, for up to {checks} checks.",
                              "am": "ፈቃዱ ባለፉት {months} ወራት የነበሩ ብድሮችዎን ይሸፍናል፤ እስከ {checks} ጊዜ ብቻ ሊታይ ይችላል።"},
    "message.consent_payments": {"en": "It also shows your regular payments, such as bills, rent and Equb.",
                                 "am": "እንደ ደረሰኝ ክፍያ፣ ኪራይ እና እቁብ ያሉ መደበኛ ክፍያዎችዎንም ያሳያል።"},
    "me.scope_payments": {"en": "Regular payments too: bills, rent, Equb.", "am": "መደበኛ ክፍያዎችም፦ ደረሰኞች፣ ኪራይ፣ እቁብ።"},
    "message.consent_identity": {"en": "Fayda will also give them your {fields}.",
                                 "am": "ፋይዳ እነዚህንም መረጃዎች ይሰጣቸዋል፦ {fields}።"},
    "field.name": {"en": "full name", "am": "ሙሉ ስም"},
    "field.birthdate": {"en": "date of birth", "am": "የትውልድ ቀን"},
    "field.gender": {"en": "sex", "am": "ጾታ"},
    "field.address": {"en": "address", "am": "አድራሻ"},
    "field.phone_number": {"en": "phone number", "am": "ስልክ ቁጥር"},
    "me.withdraw": {"en": "Withdraw", "am": "ፈቃዴን አንሳ"},
    "me.no_consents": {"en": "No lender may see your record now.", "am": "አሁን መዝገብዎን እንዲያይ የተፈቀደለት አበዳሪ የለም።"},
    "me.holders": {"en": "Lenders that hold my loans", "am": "ብድሮቼን የያዙ አበዳሪዎች"},
    "me.review": {"en": "Ask for a person to review", "am": "ሠራተኛ በድጋሚ እንዲያየው ጠይቅ"},
    "me.review_sent": {"en": "Sent. Case {case}: {next}", "am": "ተልኳል። ጉዳይ {case}፦ {next}"},
    "me.alert": {"en": "Set a fraud alert", "am": "የማጭበርበር ማስጠንቀቂያ አብራ"},
    "me.alert_off": {"en": "Remove the fraud alert", "am": "የማጭበርበር ማስጠንቀቂያውን አጥፋ"},
    "me.alert_on": {"en": "A fraud alert is on until {until}. Lenders are told to make sure it is really you.",
                    "am": "እስከ {until} የማጭበርበር ማስጠንቀቂያ በርቷል። አበዳሪዎች በእርግጥ እርስዎ መሆንዎን እንዲያረጋግጡ ይነገራቸዋል።"},
    "me.unlock": {"en": "Unlock my record", "am": "መዝገቤን ክፈት"},
    "me.unlock_wait": {"en": "Your record will unlock on {when}. Until then no lender can ask. Lock it again to cancel.",
                       "am": "መዝገብዎ {when} ይከፈታል። እስከዚያ ማንም አበዳሪ መጠየቅ አይችልም። ለመሰረዝ እንደገና ይቆልፉት።"},
    "me.verified_record": {"en": "checked your signed record", "am": "የተፈረመ መዝገብዎን አረጋግጧል"},
    "me.cashflow_viewed": {"en": "looked at the statement you gave them", "am": "የሰጡትን የሂሳብ መግለጫ አይቷል"},
    "me.wallet_title": {"en": "A signed copy of my record", "am": "የተፈረመ የመዝገቤ ቅጂ"},
    "me.wallet_add": {"en": "Add to my Fayda wallet", "am": "ወደ ፋይዳ ዋሌቴ ጨምር"},
    "me.wallet_pin": {"en": "Scan this with your wallet. It will ask for this PIN: {pin}",
                      "am": "ይህን በዋሌትዎ ይቃኙ። ይህን ፒን ይጠይቃል፦ {pin}"},
    "me.wallet_copy": {"en": "Get a signed copy to share", "am": "ለማጋራት የተፈረመ ቅጂ ውሰድ"},
    "me.wallet_choose": {"en": "Choose what to share. The lender can check that FINline signed it.",
                         "am": "ምን እንደሚያጋሩ ይምረጡ። አበዳሪው ፊንላይን እንደፈረመው ማረጋገጥ ይችላል።"},
    "me.wallet_note": {"en": "It works for 30 days. You can stop it sooner.", "am": "ለ30 ቀናት ያገለግላል። ከዚያ በፊት ማቆም ይችላሉ።"},
    "me.wallet_stop": {"en": "Stop it working", "am": "እንዳይሰራ አቁም"},
    "me.wallet_stopped": {"en": "stopped", "am": "ቆሟል"},
    "me.copy": {"en": "Copy", "am": "ቅዳ"},
    "me.signin_fayda": {"en": "Sign in with Fayda", "am": "በፋይዳ ይግቡ"},
    "me.fayda_failed": {"en": "Sign in with Fayda did not finish. Please try again.",
                        "am": "በፋይዳ መግባት አልተጠናቀቀም። እባክዎ እንደገና ይሞክሩ።"},
    "me.fact_score": {"en": "Score", "am": "ውጤት"},
    "me.fact_band": {"en": "Band", "am": "ደረጃ"},
    "me.fact_reasons": {"en": "Reasons", "am": "ምክንያቶች"},
    "me.fact_loans_repaid": {"en": "Loans repaid", "am": "የተከፈሉ ብድሮች"},
    "me.fact_on_time_percent": {"en": "Payments on time", "am": "በጊዜ የተከፈሉ ክፍያዎች"},
    "me.fact_loans_open_now": {"en": "Loans open now", "am": "አሁን ክፍት ብድሮች"},
    "me.complain_title": {"en": "Make a complaint", "am": "ቅሬታ ያቅርቡ"},
    "me.complain_about": {"en": "About", "am": "ስለ"},
    "me.complain_service": {"en": "FINline itself", "am": "ፊንላይን ራሱ"},
    "me.complain_send": {"en": "Send the complaint", "am": "ቅሬታውን ላክ"},
    "me.complain_sent": {"en": "Case {case}. {next} Answer by {by}.", "am": "ጉዳይ {case}። {next} እስከ {by} ምላሽ ይሰጣል።"},
    "me.asks_alerts": {"en": "{lender} asks to be told for {months} months if you fall behind with another lender. Saying no does not affect your loan.",
                       "am": "{lender} ለ{months} ወር በሌላ ብድር ቢዘገዩ ማወቅ ይፈልጋል። እምቢ ቢሉ ብድርዎ አይነካም።"},
    "me.alert_checked": {"en": "checked whether you fell behind with another lender", "am": "በሌላ ብድር መዘግየትዎን አረጋግጧል"},
    "me.guarantor": {"en": "You guarantee this loan", "am": "ለዚህ ብድር ዋስ ነዎት"},
    "me.group": {"en": "Group loan", "am": "የቡድን ብድር"},
    "me.keep_locked": {"en": "Keep it locked", "am": "እንደተቆለፈ ይቆይ"},
    "me.asks": {"en": "{lender} asks to see your record for: {purpose}.",
                "am": "{lender} መዝገብዎን ለማየት ይጠይቃል። ምክንያት፦ {purpose}።"},
    "me.code": {"en": "Code from Fayda", "am": "ከፋይዳ የተላከው ኮድ"},
    "me.agree": {"en": "Agree", "am": "እስማማለሁ"},
    "me.refuse": {"en": "Refuse", "am": "አልስማማም"},
    "me.not_listed": {"en": "Not asked about anyone yet, because they have not sent their customer list: {names}",
                      "am": "የደንበኞቻቸውን ዝርዝር ስላልላኩ ገና ስለማንም አልተጠየቁም፦ {names}"},
    "me.locked": {"en": "Your record is locked. No lender can ask to see it.", "am": "መዝገብዎ ተቆልፏል። ማንም አበዳሪ ለማየት መጠየቅ አይችልም።"},
    "me.draft": {"en": "", "am": "የአማርኛው ጽሑፍ ረቂቅ ነው፤ በአማርኛ ተናጋሪ ገና አልታረመም።"},
    # The borrower app (web/app.html, at /app). GET /v1/labels?page=app sends these with every me.* label above.
    "app.product": dict(PRODUCT),
    "app.nav": {"en": "Main menu", "am": "ዋና ማውጫ"},
    "app.back": {"en": "Back", "am": "ተመለስ"},
    "app.tab_home": {"en": "Home", "am": "መነሻ"},
    "app.tab_requests": {"en": "Requests", "am": "ጥያቄዎች"},
    "app.tab_activity": {"en": "Activity", "am": "እንቅስቃሴ"},
    "app.tab_loans": {"en": "Loans", "am": "ብድሮች"},
    "app.tab_more": {"en": "More", "am": "ተጨማሪ"},
    "app.signin_lead": {"en": "See your repayment record, choose who may see it, and lock it when you want.",
                        "am": "የብድር ክፍያ ታሪክዎን ይመልከቱ፣ ማን ሊያየው እንደሚችል ይወስኑ፣ ሲፈልጉም ይቆልፉት።"},
    "app.fin": {"en": "Your Fayda number", "am": "የፋይዳ ቁጥርዎ"},
    "app.fin_hint": {"en": "12 digits", "am": "12 አሃዝ"},
    "app.send_code": {"en": "Send me a code", "am": "ኮድ ይላኩልኝ"},
    "app.code_sent": {"en": "Fayda sent a 6-digit code to the phone number it holds for you.",
                      "am": "ፋይዳ ለእርስዎ በያዘው ስልክ ቁጥር ባለ 6 አሃዝ ኮድ ልኳል።"},
    "app.signin": {"en": "Sign in", "am": "ይግቡ"},
    "app.other_number": {"en": "Use another Fayda number", "am": "ሌላ የፋይዳ ቁጥር ይጠቀሙ"},
    "app.demo_code": {"en": "Demo only: your code is {code}. A real person gets it by text message. Tap to fill it in.",
                      "am": "ማሳያ ብቻ፦ ኮድዎ {code} ነው። እውነተኛ ሰው በአጭር የጽሑፍ መልእክት ይቀበለዋል። ለመሙላት ይንኩ።"},
    "app.demo_people": {"en": "Demo: made-up people to try", "am": "ማሳያ፦ ለሙከራ የተፈጠሩ ሰዎች"},
    "app.or": {"en": "or", "am": "ወይም"},
    "app.private": {"en": "Only you see this. A lender sees your record only after you agree.",
                    "am": "ይህን የሚያዩት እርስዎ ብቻ ነዎት። አበዳሪ መዝገብዎን የሚያየው እርስዎ ከተስማሙ በኋላ ብቻ ነው።"},
    "app.out_of": {"en": "out of 100", "am": "ከ100"},
    "app.band_line": {"en": "Your record is {band}", "am": "መዝገብዎ {band} ነው"},
    "app.top_reasons": {"en": "What shapes your score", "am": "ውጤትዎን የሚወስኑት"},
    "app.waiting": {"en": "Requests waiting: {count}", "am": "የሚጠብቁ ጥያቄዎች፦ {count}"},
    "app.answer_now": {"en": "Answer now", "am": "አሁን ይመልሱ"},
    "app.protect": {"en": "Protect my record", "am": "መዝገቤን ጠብቅ"},
    "app.state_locked": {"en": "Locked now", "am": "አሁን ተቆልፏል"},
    "app.state_unlocked": {"en": "Not locked", "am": "አልተቆለፈም"},
    "app.state_unlocking": {"en": "Unlocks on {when}", "am": "{when} ይከፈታል"},
    "app.state_alert_on": {"en": "On until {until}", "am": "እስከ {until} በርቷል"},
    "app.state_alert_off": {"en": "Off", "am": "ጠፍቷል"},
    "app.see_all": {"en": "See all", "am": "ሁሉንም ይመልከቱ"},
    "app.requests_lead": {"en": "Nothing is shared until you agree with the code Fayda sent you.",
                          "am": "ፋይዳ በላከልዎ ኮድ እስኪስማሙ ድረስ ምንም አይጋራም።"},
    "app.pending": {"en": "Waiting for your answer", "am": "መልስዎን የሚጠብቁ"},
    "app.no_requests": {"en": "No requests are waiting.", "am": "የሚጠብቅ ጥያቄ የለም።"},
    "app.new_request": {"en": "New request", "am": "አዲስ ጥያቄ"},
    "app.they_see": {"en": "What they would see", "am": "የሚያዩት"},
    "app.details_asked": {"en": "Details Fayda gives for their form", "am": "ፋይዳ ለቅጻቸው የሚሰጣቸው መረጃዎች"},
    "app.code_hint": {"en": "Fayda sent this code to your phone with the request.", "am": "ፋይዳ ይህን ኮድ ከጥያቄው ጋር ወደ ስልክዎ ልኳል።"},
    "app.agreed": {"en": "Done. {lender} may now see your record.", "am": "ተጠናቋል። {lender} አሁን መዝገብዎን ማየት ይችላል።"},
    "app.refused_done": {"en": "Refused. {lender} cannot see your record.", "am": "ተከልክሏል። {lender} መዝገብዎን ማየት አይችልም።"},
    "app.withdrawn": {"en": "Withdrawn. {lender} can no longer see your record.",
                      "am": "ፈቃድዎ ተነስቷል። {lender} ከእንግዲህ መዝገብዎን ማየት አይችልም።"},
    "app.allowed": {"en": "Allowed", "am": "ተፈቅዷል"},
    "app.purpose": {"en": "For: {purpose}", "am": "ምክንያት፦ {purpose}"},
    "app.until": {"en": "Until {until}", "am": "እስከ {until}"},
    "app.checks_used": {"en": "Checks used: {used} of {max}", "am": "የተደረጉ ምርመራዎች፦ ከ{max} {used}"},
    "app.activity_lead": {"en": "Every lender that looked at your record, and what they decided.",
                          "am": "መዝገብዎን ያየ እያንዳንዱ አበዳሪና የወሰነው።"},
    "app.no_decisions": {"en": "No decisions yet.", "am": "እስካሁን ውሳኔ የለም።"},
    "app.loans_lead": {"en": "Your loans as the lenders report them.", "am": "አበዳሪዎች እንደዘገቡት ብድሮችዎ።"},
    "app.no_loans": {"en": "No loans on your record yet.", "am": "በመዝገብዎ ላይ ገና ብድር የለም።"},
    "app.birr": {"en": "{amount} birr", "am": "{amount} ብር"},
    "app.sign_out": {"en": "Sign out", "am": "ይውጡ"},
    "app.complain_text": {"en": "What happened?", "am": "ምን ተፈጠረ?"},
    "app.complain_short": {"en": "Please write a few words.", "am": "እባክዎ ጥቂት ቃላት ይጻፉ።"},
    "app.copied": {"en": "Copied.", "am": "ተቀድቷል።"},
    "app.signed_copies": {"en": "Copies you made", "am": "የሠሯቸው ቅጂዎች"},
    "app.err_bad_fin": {"en": "A Fayda number has 12 digits.", "am": "የፋይዳ ቁጥር 12 አሃዝ ነው።"},
    "app.err_code_format": {"en": "The code has 6 digits.", "am": "ኮዱ 6 አሃዝ ነው።"},
    "app.err_bad_code": {"en": "The code did not match. Please try again.", "am": "ኮዱ አልተዛመደም። እባክዎ እንደገና ይሞክሩ።"},
    "app.err_code_needed": {"en": "Type the code Fayda sent you.", "am": "ፋይዳ የላከልዎን ኮድ ያስገቡ።"},
    "app.err_too_many": {"en": "Too many tries in the last hour. Please try again later.",
                         "am": "ባለፈው አንድ ሰዓት ብዙ ሙከራዎች ተደርገዋል። እባክዎ ቆይተው ይሞክሩ።"},
    "app.err_identity_failed": {"en": "Fayda is not answering. Please try again shortly.",
                                "am": "ፋይዳ ምላሽ እየሰጠ አይደለም። እባክዎ ትንሽ ቆይተው ይሞክሩ።"},
    "app.err_no_session": {"en": "You were signed out. Please sign in again.", "am": "ከመለያዎ ወጥተዋል። እባክዎ እንደገና ይግቡ።"},
    "app.err_consent_state": {"en": "This request is no longer waiting.", "am": "ይህ ጥያቄ ከእንግዲህ መልስ አይጠብቅም።"},
    "app.err_generic": {"en": "Something went wrong. Please try again.", "am": "የሆነ ችግር ተፈጥሯል። እባክዎ እንደገና ይሞክሩ።"},
    # 0.20: the app redesigned as a phone app for everyone: short words, one job per screen
    "app.score_title": {"en": "Repayment score", "am": "የክፍያ ነጥብ"},
    "app.hide_score": {"en": "Hide score", "am": "ነጥቡን ደብቅ"},
    "app.show_score": {"en": "Show score", "am": "ነጥቡን አሳይ"},
    "app.wants": {"en": "wants to see your repayment record", "am": "የብድር ክፍያ መዝገብዎን ማየት ይፈልጋል"},
    "app.wants_alerts": {"en": "wants to know if you fall behind with another lender",
                         "am": "በሌላ አበዳሪ ክፍያ ቢዘገዩ ማወቅ ይፈልጋል"},
    "app.row_for": {"en": "For", "am": "ምክንያት"},
    "app.row_history": {"en": "Loans it sees", "am": "የሚያያቸው ብድሮች"},
    "app.history_val": {"en": "The last {months} months", "am": "ያለፉት {months} ወራት"},
    "app.row_checks": {"en": "Checks", "am": "ፍተሻ"},
    "app.checks_val": {"en": "Up to {max}", "am": "እስከ {max} ጊዜ"},
    "app.row_also": {"en": "Also", "am": "በተጨማሪ"},
    "app.payments_val": {"en": "Regular payments: bills, rent, Equb", "am": "መደበኛ ክፍያዎች፦ ደረሰኞች፣ ኪራይ፣ እቁብ"},
    "app.row_fayda": {"en": "From Fayda", "am": "ከፋይዳ"},
    "app.row_length": {"en": "For how long", "am": "ለምን ያህል ጊዜ"},
    "app.months_val": {"en": "{months} months", "am": "{months} ወራት"},
    "app.enter_code": {"en": "Enter the code Fayda sent to your phone", "am": "ፋይዳ ወደ ስልክዎ የላከውን ኮድ ያስገቡ"},
    "app.code_title": {"en": "Enter the code", "am": "ኮዱን ያስገቡ"},
    "app.tile_lock": {"en": "Record lock", "am": "የመዝገብ ቁልፍ"},
    "app.tile_alert": {"en": "Fraud alert", "am": "የማጭበርበር ማንቂያ"},
    "app.tile_copy": {"en": "Signed copy", "am": "የተፈረመ ቅጂ"},
    "app.tile_improve": {"en": "Improve score", "am": "ነጥብ ማሻሻያ"},
    "app.tile_complain": {"en": "Complaint", "am": "ቅሬታ"},
    "app.dispute": {"en": "Report a mistake", "am": "ስህተት ያሳውቁ"},
    "app.dispute_reason": {"en": "What is wrong?", "am": "ምን ተሳስቷል?"},
    "app.dispute.not_mine": {"en": "This loan is not mine", "am": "ይህ ብድር የእኔ አይደለም"},
    "app.dispute.paid_on_time": {"en": "I paid on time", "am": "በጊዜው ከፍያለሁ"},
    "app.dispute.wrong_amount": {"en": "The amount is wrong", "am": "መጠኑ ተሳስቷል"},
    "app.dispute.wrong_dates": {"en": "The dates are wrong", "am": "ቀኖቹ ተሳስተዋል"},
    "app.dispute.shown_open_but_closed": {"en": "I already closed this loan", "am": "ይህን ብድር አስቀድሜ ዘግቻለሁ"},
    "app.dispute.identity_theft": {"en": "Someone used my identity", "am": "ሌላ ሰው ማንነቴን ተጠቅሟል"},
    "app.dispute.other": {"en": "Something else", "am": "ሌላ ነገር"},
    "app.dispute_note": {"en": "Tell us more", "am": "ተጨማሪ ይንገሩን"},
    "app.dispute_send": {"en": "Send", "am": "ላክ"},
    "app.dispute_sent": {"en": "Sent. {lender} must answer within 5 working days. Until then this loan is left out of your score.",
                         "am": "ተልኳል። {lender} በ5 የሥራ ቀናት ውስጥ መመለስ አለበት። እስከዚያ ይህ ብድር በነጥብዎ ውስጥ አይቆጠርም።"},
    "app.wants_repeat": {"en": "wants to see your record before each new loan", "am": "ከእያንዳንዱ አዲስ ብድር በፊት መዝገብዎን ማየት ይፈልጋል"},
    "app.checks_repeat_val": {"en": "Up to 4 in any 30 days", "am": "በ30 ቀን ቢበዛ 4 ጊዜ"},
    "app.stop_any_time": {"en": "Stop it any time", "am": "በማንኛውም ጊዜ ያቁሙ"},
    "app.stop_val": {"en": "Withdraw here, or lock your record", "am": "እዚህ ያንሱ፣ ወይም መዝገብዎን ይቆልፉ"},
    "sms.request": {"en": "{lender} asks to see your repayment record for: {purpose}. Nothing is shared until you agree with a "
                          "Fayda code. To answer, open the FINline app or dial the FINline menu.",
                    "am": "{lender} የክፍያ መዝገብዎን ለማየት ይጠይቃል። ምክንያት፦ {purpose}። በፋይዳ ኮድ እስኪስማሙ ምንም አይጋራም። "
                          "ለመመለስ የፊንላይን መተግበሪያን ይክፈቱ ወይም የፊንላይን ማውጫ ይደውሉ።"},
    "inbox.dispute_corrected": {"en": "{lender} corrected the entry you disputed. Your record now shows the change.",
                                "am": "{lender} የተቃወሙትን መረጃ አስተካክሏል። መዝገብዎ አሁን ለውጡን ያሳያል።"},
    "inbox.dispute_upheld": {"en": "{lender} checked the entry you disputed and says it is right: {answer} If you disagree, make a complaint.",
                             "am": "{lender} የተቃወሙትን መረጃ አጣርቶ ትክክል ነው ብሏል፦ {answer} ካልተስማሙ አቤቱታ ያቅርቡ።"},
    "inbox.case_answered": {"en": "Answer to case {case}: {answer}", "am": "ለጉዳይ {case} የተሰጠ መልስ፦ {answer}"},
    "inbox.dispute_overdue": {"en": "{lender} has not answered your dispute in time. FINline staff are following it up. The loan stays out of your score meanwhile.",
                              "am": "{lender} ለቅሬታዎ በጊዜው አልመለሰም። የፊንላይን ሠራተኞች እየተከታተሉት ነው። እስከዚያ ብድሩ ከነጥብዎ ውጭ ይሆናል።"},
    "inbox.correction_told": {"en": "{count} lenders that checked your record were told of the correction.",
                              "am": "መዝገብዎን ያዩ {count} አበዳሪዎች ስለ ማስተካከያው ተነግሯቸዋል።"},
    "inbox.refused": {"en": "{lender} did not approve your application.", "am": "{lender} ማመልከቻዎን አልፈቀደም።"},
    "keep.loans": {"en": "Your loans: never kept. They are fetched from the lenders for each check and then discarded.",
                   "am": "ብድሮችዎ፦ አይቀመጡም። ለእያንዳንዱ ፍተሻ ከአበዳሪዎች ይገኛሉ፣ ከዚያም ይጣላሉ።"},
    "keep.fayda_details": {"en": "Details Fayda fills in a lender's form with: at most 24 hours, locked, then deleted.",
                           "am": "ፋይዳ ለአበዳሪ ቅጽ የሚሰጣቸው ዝርዝሮች፦ ቢበዛ 24 ሰዓት፣ ተቆልፈው፣ ከዚያም ይሰረዛሉ።"},
    "keep.sign_in": {"en": "Your sign-in: 10 minutes.", "am": "መግቢያዎ፦ 10 ደቂቃ።"},
    "keep.phone_links": {"en": "Which phones and devices you used (as locked fingerprints): deleted when not seen for a year.",
                         "am": "የተጠቀሟቸው ስልኮች እና መሣሪያዎች (በተቆለፈ አሻራ)፦ ለአንድ ዓመት ካልታዩ ይሰረዛሉ።"},
    "keep.closed": {"en": "Consents, disputes and complaints that have ended: deleted {days} days later.",
                    "am": "ያበቁ ፈቃዶች፣ ቅሬታዎች እና አቤቱታዎች፦ ከ{days} ቀናት በኋላ ይሰረዛሉ።"},
    "keep.closed_unset": {"en": "Consents, disputes and complaints that have ended: kept until FINline sets the period with a lawyer (planned: {days} days).",
                          "am": "ያበቁ ፈቃዶች፣ ቅሬታዎች እና አቤቱታዎች፦ ፊንላይን ከጠበቃ ጋር ጊዜውን እስኪወስን ይቀመጣሉ (የታቀደው፦ {days} ቀናት)።"},
    "keep.audit": {"en": "The log of who looked and what you agreed to: {days} days, never while a consent is in force or a dispute is open.",
                   "am": "ማን እንዳየ እና በምን እንደተስማሙ የሚያሳየው መዝገብ፦ {days} ቀናት፤ ፈቃድ ሲሠራ ወይም ቅሬታ ክፍት ሲሆን በጭራሽ አይሰረዝም።"},
    "keep.audit_unset": {"en": "The log of who looked and what you agreed to: kept as proof, until FINline sets the period with a lawyer.",
                         "am": "ማን እንዳየ እና በምን እንደተስማሙ የሚያሳየው መዝገብ፦ ፊንላይን ከጠበቃ ጋር ጊዜውን እስኪወስን እንደ ማስረጃ ይቀመጣል።"},
    "keep.why_audit": {"en": "The log of who looked and what you agreed to stays: it is the proof of your consents.",
                       "am": "ማን እንዳየ እና በምን እንደተስማሙ የሚያሳየው መዝገብ ይቀራል፦ የፈቃዶችዎ ማስረጃ ነው።"},
    "keep.why_live_consents": {"en": "Consents still in force stay until they end or you withdraw them.",
                               "am": "የሚሠሩ ፈቃዶች እስኪያበቁ ወይም እስኪያነሱ ይቀራሉ።"},
    "keep.why_upheld_disputes": {"en": "Disputes the lender answered as correct stay a year, so the same entry is not disputed again and again.",
                                  "am": "አበዳሪው ትክክል ነው ብሎ የመለሳቸው ቅሬታዎች አንድ ዓመት ይቀራሉ፤ ተመሳሳዩ መረጃ ደጋግሞ እንዳይከራከር።"},
    "keep.why_fraud_links": {"en": "Phone and device links stay while a lender may still check you, to protect you from fraud.",
                             "am": "አበዳሪ ገና ሊፈትሽዎ እስከሚችል ድረስ የስልክና የመሣሪያ ትስስሮች ከማጭበርበር ለመጠበቅ ይቀራሉ።"},
    "keep.why_open_disputes": {"en": "Open disputes stay until the lender answers.", "am": "ክፍት ቅሬታዎች አበዳሪው እስኪመልስ ይቀራሉ።"},
    "keep.why_open_cases": {"en": "Open complaints stay until they are answered.", "am": "ክፍት አቤቱታዎች መልስ እስኪያገኙ ይቀራሉ።"},
    "keep.why_lock": {"en": "Your lock stays: it protects you. Unlock it first if you want it gone.",
                      "am": "መቆለፊያዎ ይቀራል፦ ይጠብቅዎታል። እንዲጠፋ ከፈለጉ መጀመሪያ ይክፈቱት።"},
    "keep.why_pilot": {"en": "Pilot records stay until the pilot study ends.", "am": "የሙከራ መዝገቦች የሙከራው ጥናት እስኪያበቃ ይቀራሉ።"},
    "keep.why_lenders_list": {"en": "Lenders that hold your loans keep you on their customer list; ask them to take you off.",
                              "am": "ብድሮችዎን የያዙ አበዳሪዎች በደንበኛ ዝርዝራቸው ያስቀምጡዎታል፤ እንዲያወጡዎት ይጠይቋቸው።"},
    "app.keep_title": {"en": "How long FINline keeps things", "am": "ፊንላይን ነገሮችን ለምን ያህል ጊዜ ያስቀምጣል"},
    "app.erase": {"en": "Delete what FINline holds about me", "am": "ፊንላይን ስለእኔ የያዘውን ሰርዝ"},
    "app.erase_confirm": {"en": "Tap again to delete. This cannot be undone.", "am": "ለመሰረዝ እንደገና ይጫኑ። መመለስ አይቻልም።"},
    "app.erased": {"en": "Deleted. What stays, and why:", "am": "ተሰርዟል። የሚቀረው እና ለምን፦"},
    "app.pilot_note": {"en": "Pilot: this lender is testing FINline with FaydaVerse, and you were picked at random to use it. You can still refuse.",
                       "am": "ሙከራ፦ ይህ አበዳሪ ፊንላይንን ከፋይዳቨርስ ጋር እየሞከረ ነው፣ እርስዎም በዕጣ ተመርጠዋል። አሁንም እምቢ ማለት ይችላሉ።"},
    # The lender console (web/console.html): each English phrase and its Amharic draft. The console swaps exact phrases.
    "console.t000": {"en": 'Lending', "am": 'ብድር'},
    "console.t001": {"en": 'Connection', "am": 'ግንኙነት'},
    "console.t002": {"en": 'Account', "am": 'መለያ'},
    "console.t003": {"en": 'Lender console', "am": 'የአበዳሪ መቆጣጠሪያ'},
    "console.t004": {"en": 'New check', "am": 'አዲስ ፍተሻ'},
    "console.t005": {"en": 'Requests', "am": 'ጥያቄዎች'},
    "console.t006": {"en": 'Disputes', "am": 'ቅሬታዎች'},
    "console.t007": {"en": 'Cases', "am": 'ጉዳዮች'},
    "console.t008": {"en": 'Pilot', "am": 'ሙከራ'},
    "console.t009": {"en": 'Test the score', "am": 'ነጥቡን ፈትሽ'},
    "console.t010": {"en": 'Check a file', "am": 'ፋይል ፈትሽ'},
    "console.t011": {"en": 'Billing', "am": 'ክፍያ'},
    "console.t012": {"en": 'Limit rules', "am": 'የገደብ ደንቦች'},
    "console.t013": {"en": 'Integrations', "am": 'ውህደቶች'},
    "console.t014": {"en": 'Security', "am": 'ደህንነት'},
    "console.t015": {"en": 'Team', "am": 'ቡድን'},
    "console.t016": {"en": 'Sign in', "am": 'ግባ'},
    "console.t017": {"en": 'Use your own staff account. Accounts are never shared.', "am": 'የራስዎን የሠራተኛ መለያ ይጠቀሙ። መለያ አይጋራም።'},
    "console.t018": {"en": 'User name', "am": 'የተጠቃሚ ስም'},
    "console.t019": {"en": 'Password', "am": 'የይለፍ ቃል'},
    "console.t020": {"en": 'Code from your authenticator app', "am": 'ከማረጋገጫ መተግበሪያዎ የመጣ ኮድ'},
    "console.t021": {"en": "Repayment records any lender can use, with the person's consent.", "am": 'ማንኛውም አበዳሪ በሰውየው ፈቃድ የሚጠቀምበት የክፍያ መዝገብ።'},
    "console.t022": {"en": 'The applicant approves on their own phone with a Fayda code.', "am": 'አመልካቹ በራሱ ስልክ በፋይዳ ኮድ ያጸድቃል።'},
    "console.t023": {"en": 'A score with plain reasons, and the loans open elsewhere.', "am": 'ግልጽ ምክንያት ያለው ነጥብ፣ እና በሌላ ቦታ ያሉ ክፍት ብድሮች።'},
    "console.t024": {"en": "Each lender's records stay with that lender.", "am": 'የእያንዳንዱ አበዳሪ መዝገብ ከራሱ ጋር ይቀራል።'},
    "console.t025": {"en": 'Ask the applicant for consent. They agree on their own phone; nothing reaches you before that.', "am": 'አመልካቹን ፈቃድ ይጠይቁ። በራሱ ስልክ ይስማማል፤ ከዚያ በፊት ምንም አይደርስዎትም።'},
    "console.t026": {"en": "Applicant's Fayda number", "am": 'የአመልካቹ የፋይዳ ቁጥር'},
    "console.t027": {"en": 'Purpose the applicant will see', "am": 'አመልካቹ የሚያየው ዓላማ'},
    "console.t028": {"en": 'History to see', "am": 'የሚታየው ታሪክ'},
    "console.t029": {"en": 'Checks this consent allows', "am": 'ይህ ፈቃድ የሚፈቅዳቸው ፍተሻዎች'},
    "console.t030": {"en": 'Loan amount asked for (birr)', "am": 'የተጠየቀው የብድር መጠን (ብር)'},
    "console.t031": {"en": 'Fill the application form from Fayda', "am": 'የማመልከቻ ቅጹን ከፋይዳ ሙላ'},
    "console.t032": {"en": 'Only the details chosen here. Never the photo, fingerprints or the Fayda number.', "am": 'እዚህ የተመረጡት ዝርዝሮች ብቻ። ፎቶ፣ የጣት አሻራ ወይም የፋይዳ ቁጥር በጭራሽ።'},
    "console.t033": {"en": 'Wider data, shown beside the score and never in it', "am": 'ተጨማሪ መረጃ፣ ከነጥቡ ጎን የሚታይ እንጂ በውስጡ ያልሆነ'},
    "console.t034": {"en": 'Regular payments: bills, rent, Equb, savings', "am": 'መደበኛ ክፍያዎች፦ ሂሳቦች፣ ኪራይ፣ እቁብ፣ ቁጠባ'},
    "console.t035": {"en": 'The applicant sees your name, the purpose and what you will see.', "am": 'አመልካቹ ስምዎን፣ ዓላማውን እና የሚያዩትን ያያል።'},
    "console.t036": {"en": 'Send the request', "am": 'ጥያቄውን ላክ'},
    "console.t037": {"en": 'How a check works', "am": 'ፍተሻ እንዴት እንደሚሠራ'},
    "console.t038": {"en": 'You ask', "am": 'እርስዎ ይጠይቃሉ'},
    "console.t039": {"en": 'The applicant gets the request on their phone, in their language.', "am": 'አመልካቹ ጥያቄውን በስልኩ፣ በቋንቋው ይቀበላል።'},
    "console.t040": {"en": 'They agree', "am": 'ይስማማሉ'},
    "console.t041": {"en": 'With the code Fayda sends them, in the app or on any basic phone.', "am": 'ፋይዳ በሚልክላቸው ኮድ፣ በመተግበሪያው ወይም በማንኛውም ተራ ስልክ።'},
    "console.t042": {"en": 'You read and decide', "am": 'ያነባሉ፣ ይወስናሉ'},
    "console.t043": {"en": 'A score with reasons, loans open elsewhere and warnings. Your staff decide.', "am": 'ምክንያት ያለው ነጥብ፣ በሌላ ቦታ ያሉ ብድሮች እና ማስጠንቀቂያዎች። ሠራተኞችዎ ይወስናሉ።'},
    "console.t044": {"en": 'Last 12 months', "am": 'ያለፉት 12 ወራት'},
    "console.t045": {"en": 'Last 24 months', "am": 'ያለፉት 24 ወራት'},
    "console.t046": {"en": 'Last 36 months', "am": 'ያለፉት 36 ወራት'},
    "console.t047": {"en": 'Last 60 months', "am": 'ያለፉት 60 ወራት'},
    "console.t048": {"en": '1 check', "am": '1 ፍተሻ'},
    "console.t049": {"en": '2 checks', "am": '2 ፍተሻዎች'},
    "console.t050": {"en": '3 checks', "am": '3 ፍተሻዎች'},
    "console.t051": {"en": 'Applicant', "am": 'አመልካች'},
    "console.t052": {"en": 'Waiting for the applicant', "am": 'አመልካቹን በመጠበቅ ላይ'},
    "console.t053": {"en": 'They agree on their own phone with the code Fayda sends them. This page updates by itself.', "am": 'ፋይዳ በሚልክላቸው ኮድ በራሳቸው ስልክ ይስማማሉ። ይህ ገጽ በራሱ ይታደሳል።'},
    "console.t054": {"en": 'The applicant agreed', "am": 'አመልካቹ ተስማማ'},
    "console.t055": {"en": 'Run the check', "am": 'ፍተሻውን አካሂድ'},
    "console.t056": {"en": 'Checked', "am": 'ተፈትሿል'},
    "console.t057": {"en": 'Run the check to read their record. Each check uses one of the checks they allowed.', "am": 'መዝገባቸውን ለማንበብ ፍተሻውን ያካሂዱ። እያንዳንዱ ፍተሻ ከፈቀዱት አንዱን ይጠቀማል።'},
    "console.t058": {"en": 'Fill the form from Fayda', "am": 'ቅጹን ከፋይዳ ሙላ'},
    "console.t059": {"en": 'Form filled', "am": 'ቅጹ ተሞልቷል'},
    "console.t060": {"en": 'Application form', "am": 'የማመልከቻ ቅጽ'},
    "console.t061": {"en": 'Verified by Fayda', "am": 'በፋይዳ የተረጋገጠ'},
    "console.t062": {"en": 'Consent', "am": 'ፈቃድ'},
    "console.t063": {"en": 'History', "am": 'ታሪክ'},
    "console.t064": {"en": 'Checks', "am": 'ፍተሻዎች'},
    "console.t065": {"en": 'Valid until', "am": 'የሚያገለግለው እስከ'},
    "console.t066": {"en": 'Shares', "am": 'የሚያጋራው'},
    "console.t067": {"en": 'From Fayda', "am": 'ከፋይዳ'},
    "console.t068": {"en": 'Agreed', "am": 'የተስማማበት'},
    "console.t069": {"en": 'Not yet', "am": 'ገና'},
    "console.t070": {"en": 'Signed consent record', "am": 'የተፈረመ የፈቃድ መዝገብ'},
    "console.t071": {"en": 'What shaped the score', "am": 'ነጥቡን የቀረጹት'},
    "console.t072": {"en": 'Repayment facts only, with the points each reason added or took away', "am": 'የክፍያ እውነታዎች ብቻ፣ እያንዳንዱ ምክንያት የጨመረው ወይም የቀነሰው ነጥብ'},
    "console.t073": {"en": 'Likely not to repay', "am": 'የመክፈል ዕድሉ ዝቅተኛ'},
    "console.t074": {"en": 'Suggested first limit', "am": 'የተጠቆመ የመጀመሪያ ገደብ'},
    "console.t075": {"en": 'A starting point your policy can change', "am": 'ፖሊሲዎ ሊቀይረው የሚችል መነሻ'},
    "console.t076": {"en": 'Open elsewhere', "am": 'በሌላ ቦታ ክፍት'},
    "console.t077": {"en": 'At other lenders, now', "am": 'አሁን፣ በሌሎች አበዳሪዎች'},
    "console.t078": {"en": 'Lenders answered', "am": 'የመለሱ አበዳሪዎች'},
    "console.t079": {"en": 'Asked for this check', "am": 'ለዚህ ፍተሻ የተጠየቁ'},
    "console.t080": {"en": 'About these numbers', "am": 'ስለእነዚህ ቁጥሮች'},
    "console.t081": {"en": 'This score advises. Your own staff and rules make the decision.', "am": 'ይህ ነጥብ ይመክራል። ውሳኔውን የእርስዎ ሠራተኞች እና ደንቦች ይወስናሉ።'},
    "console.t082": {"en": 'Approve', "am": 'አጽድቅ'},
    "console.t083": {"en": 'Decline and send the notice', "am": 'ውድቅ አድርግ፣ ማሳወቂያውን ላክ'},
    "console.t084": {"en": 'National Bank bureau check', "am": 'የብሔራዊ ባንክ የብድር መረጃ ፍተሻ'},
    "console.t085": {"en": 'Choose…', "am": 'ይምረጡ…'},
    "console.t086": {"en": 'Checked: no record there', "am": 'ተፈትሿል፦ መዝገብ የለም'},
    "console.t087": {"en": 'Checked: has a record', "am": 'ተፈትሿል፦ መዝገብ አለ'},
    "console.t088": {"en": 'Not checked yet', "am": 'ገና አልተፈተሸም'},
    "console.t089": {"en": "Every loan needs your own check at the National Bank's Credit Reference System (CRB/02/2019 Art. 8.1). FINline adds to it, never replaces it. Only whether the applicant has a record there is kept: never its contents, never shown to another lender.", "am": 'እያንዳንዱ ብድር በብሔራዊ ባንክ የብድር መረጃ ሥርዓት የእርስዎን ፍተሻ ይፈልጋል (CRB/02/2019 አንቀጽ 8.1)። ፊንላይን ይጨምርበታል እንጂ አይተካውም። የሚቀመጠው አመልካቹ እዚያ መዝገብ ያለው መሆኑ ብቻ ነው፤ ይዘቱ በጭራሽ፣ ለሌላ አበዳሪም አይታይም።'},
    "console.t090": {"en": "Check the applicant at the National Bank's Credit Reference System before you lend (CRB/02/2019 Art. 8.1), then say what you found.", "am": 'ከማበደርዎ በፊት አመልካቹን በብሔራዊ ባንክ የብድር መረጃ ሥርዓት ይፈትሹ (CRB/02/2019 አንቀጽ 8.1)፣ ከዚያ ያገኙትን ይናገሩ።'},
    "console.t091": {"en": "Approved. Recorded in the applicant's own record.", "am": 'ጸድቋል። በአመልካቹ የራሱ መዝገብ ተመዝግቧል።'},
    "console.t092": {"en": 'Declined. This notice goes to the applicant by text message, in their language:', "am": 'ውድቅ ተደርጓል። ይህ ማሳወቂያ ለአመልካቹ በጽሑፍ መልዕክት፣ በቋንቋው ይላካል፦'},
    "console.t093": {"en": 'Regular payments', "am": 'መደበኛ ክፍያዎች'},
    "console.t094": {"en": 'Strong', "am": 'ጠንካራ'},
    "console.t095": {"en": 'Fair', "am": 'መካከለኛ'},
    "console.t096": {"en": 'Weak', "am": 'ደካማ'},
    "console.t097": {"en": 'Continue a request', "am": 'ጥያቄን ቀጥል'},
    "console.t098": {"en": 'Continue', "am": 'ቀጥል'},
    "console.t099": {"en": "FINline does not keep Fayda numbers. Type the applicant's number from the application.", "am": 'ፊንላይን የፋይዳ ቁጥሮችን አያስቀምጥም። የአመልካቹን ቁጥር ከማመልከቻው ይጻፉ።'},
    "console.t100": {"en": 'Your consent requests and where each stands. Fayda numbers are not kept: continuing a request asks for the number again.', "am": 'የፈቃድ ጥያቄዎችዎ እና የእያንዳንዳቸው ሁኔታ። የፋይዳ ቁጥሮች አይቀመጡም፤ ጥያቄን ለመቀጠል ቁጥሩ እንደገና ይጠየቃል።'},
    "console.t101": {"en": 'Requested', "am": 'የተጠየቀበት'},
    "console.t102": {"en": 'Purpose', "am": 'ዓላማ'},
    "console.t103": {"en": 'Status', "am": 'ሁኔታ'},
    "console.t104": {"en": 'Decision', "am": 'ውሳኔ'},
    "console.t105": {"en": 'Open', "am": 'ክፈት'},
    "console.t106": {"en": 'No requests yet. Start one under New check.', "am": 'እስካሁን ጥያቄ የለም። በአዲስ ፍተሻ ይጀምሩ።'},
    "console.t107": {"en": 'Decisions, last 90 days', "am": 'ውሳኔዎች፣ ያለፉት 90 ቀናት'},
    "console.t108": {"en": 'No bureau record', "am": 'የብድር መረጃ መዝገብ የሌላቸው'},
    "console.t109": {"en": 'Approved with no bureau record', "am": 'መዝገብ ሳይኖራቸው የጸደቁ'},
    "console.t110": {"en": 'Bureau not checked', "am": 'ያልተፈተሹ'},
    "console.t111": {"en": 'A person says an entry you hold about them is wrong. Answer within 5 working days (National Bank rule CRB/02/2019 Art. 9.2); the loan is left out of every score until you do.', "am": 'አንድ ሰው ስለእሱ የያዙት መረጃ ስሕተት ነው ይላል። በ5 የሥራ ቀናት ውስጥ ይመልሱ (የብሔራዊ ባንክ ደንብ CRB/02/2019 አንቀጽ 9.2)፤ እስኪመልሱ ድረስ ብድሩ ከሁሉም ነጥብ ውጭ ይሆናል።'},
    "console.t112": {"en": 'Loan', "am": 'ብድር'},
    "console.t113": {"en": 'What the person says', "am": 'ሰውየው የሚለው'},
    "console.t114": {"en": 'Answer due', "am": 'መልስ እስከ'},
    "console.t115": {"en": 'Your answer', "am": 'መልስዎ'},
    "console.t116": {"en": 'Corrected', "am": 'ተስተካክሏል'},
    "console.t117": {"en": 'Record stands', "am": 'መዝገቡ ትክክል ነው'},
    "console.t118": {"en": 'No disputes.', "am": 'ቅሬታ የለም።'},
    "console.t119": {"en": 'Corrected after you checked', "am": 'ከፈተሹ በኋላ የተስተካከሉ'},
    "console.t120": {"en": 'Told', "am": 'የተነገረበት'},
    "console.t121": {"en": 'Corrected by', "am": 'ያስተካከለው'},
    "console.t122": {"en": 'Mark as seen', "am": 'እንደታየ ምልክት አድርግ'},
    "console.t123": {"en": 'None.', "am": 'የለም።'},
    "console.t124": {"en": 'Review of a refusal', "am": 'የውድቅነት ግምገማ'},
    "console.t125": {"en": 'Complaint about you', "am": 'ስለእርስዎ አቤቱታ'},
    "console.t126": {"en": 'Your answer, in writing', "am": 'መልስዎ፣ በጽሑፍ'},
    "console.t127": {"en": 'Put right', "am": 'ተስተካክሏል'},
    "console.t128": {"en": 'Looked again: the decision stands', "am": 'እንደገና ታይቷል፦ ውሳኔው ይጸናል'},
    "console.t129": {"en": 'No fault found', "am": 'ስሕተት አልተገኘም'},
    "console.t130": {"en": 'Answer and close', "am": 'መልስ ስጥና ዝጋ'},
    "console.t131": {"en": 'Add a note, keep open', "am": 'ማስታወሻ ጨምር፣ ክፍት አቆይ'},
    "console.t132": {"en": 'No open cases.', "am": 'ክፍት ጉዳይ የለም።'},
    "console.t133": {"en": "Amharic on this console is a draft awaiting a native speaker's review.", "am": 'በዚህ መቆጣጠሪያ ላይ ያለው አማርኛ ረቂቅ ነው፤ የአፍ መፍቻ ተናጋሪ ግምገማ ይጠብቃል።'},
    "console.t134": {"en": 'Fayda can fill your application form with the details they agreed to.', "am": 'ፋይዳ የማመልከቻ ቅጽዎን በተስማሙባቸው ዝርዝሮች ሊሞላ ይችላል።'},
    "console.t135": {"en": 'record', "am": 'መዝገብ'},
    "console.t136": {"en": 'Active', "am": 'ንቁ'},
    "console.t137": {"en": 'Repayment record', "am": 'የክፍያ መዝገብ'},
    "console.t138": {"en": 'Score with reasons', "am": 'ምክንያት ያለው ነጥብ'},
    "console.t139": {"en": 'Loans open elsewhere', "am": 'በሌላ ቦታ ያሉ ክፍት ብድሮች'},
    "console.t140": {"en": 'Warnings to check', "am": 'የሚፈተሹ ማስጠንቀቂያዎች'},
    "console.t141": {"en": 'Full name', "am": 'ሙሉ ስም'},
    "console.t142": {"en": 'Date of birth', "am": 'የትውልድ ቀን'},
    "console.t143": {"en": 'Address', "am": 'አድራሻ'},
    "console.t144": {"en": 'Sex', "am": 'ፆታ'},
    "console.t145": {"en": 'Phone number', "am": 'ስልክ ቁጥር'},
    "console.t146": {"en": 'Demo · every person and loan is made up', "am": 'ማሳያ · ሁሉም ሰው እና ብድር የተፈጠረ ነው'},
    "console.t147": {"en": 'active', "am": 'ንቁ'},
    "console.t148": {"en": 'pending', "am": 'በመጠበቅ ላይ'},
    "console.t149": {"en": 'approved', "am": 'ጸድቋል'},
    "console.t150": {"en": 'declined', "am": 'ውድቅ ተደርጓል'},
    "console.t151": {"en": 'overdue', "am": 'ጊዜው ያለፈ'},
    "console.t152": {"en": 'corrected', "am": 'ተስተካክሏል'},
    "console.t153": {"en": 'upheld', "am": 'ጸንቷል'},
    "console.t154": {"en": 'seen', "am": 'ታይቷል'},
    # Why a Fayda sign-in failed (VeriFayda 2.0 guide, sections 3.1 and 3.2)
    "fayda.reason.consent_request_rejected": {"en": 'You cancelled the Fayda sign-in. Nothing was shared.', "am": 'የፋይዳ መግቢያውን ሰርዘዋል። ምንም አልተጋራም።'},
    "fayda.reason.consent_details_rejected": {"en": 'You chose not to share the details the lender asked for. Nothing was shared.', "am": 'አበዳሪው የጠየቀውን መረጃ ላለማጋራት መርጠዋል። ምንም አልተጋራም።'},
    "fayda.reason.transaction_timeout": {"en": 'The Fayda sign-in took too long. Please start again.', "am": 'የፋይዳ መግቢያው ረጅም ጊዜ ወሰደ። እባክዎ እንደገና ይጀምሩ።'},
    "fayda.reason.invalid_transaction": {"en": 'The Fayda sign-in expired or was already used. Please start again.', "am": 'የፋይዳ መግቢያው ጊዜው አልፏል። እባክዎ እንደገና ይጀምሩ።'},
    "fayda.reason.invalid_accepted_claim": {"en": 'Fayda could not share a detail the lender needs. Please start again and accept it, or ask the lender.', "am": 'ፋይዳ አበዳሪው የሚፈልገውን መረጃ ማጋራት አልቻለም። እንደገና ይጀምሩና ይቀበሉት፣ ወይም አበዳሪውን ይጠይቁ።'},
    "fayda.reason.invalid_permitted_scope": {"en": 'This service asked Fayda for something it may not ask for. Please tell FINline.', "am": 'ይህ አገልግሎት ከፋይዳ ሊጠይቅ የማይችለውን ጠይቋል። እባክዎ ለፊንላይን ያሳውቁ።'},
    "fayda.reason.invalid_grant": {"en": 'The Fayda sign-in expired or was already used. Please start again.', "am": 'የፋይዳ መግቢያው ጊዜው አልፏል ወይም ጥቅም ላይ ውሏል። እባክዎ እንደገና ይጀምሩ።'},
    "fayda.reason.invalid_client": {"en": "FINline's connection to Fayda is not set up correctly. Please tell FINline.", "am": 'የፊንላይን ከፋይዳ ጋር ያለው ግንኙነት በትክክል አልተዘጋጀም። እባክዎ ለፊንላይን ያሳውቁ።'},
    "fayda.reason.invalid_assertion": {"en": "FINline's connection to Fayda is not set up correctly. Please tell FINline.", "am": 'የፊንላይን ከፋይዳ ጋር ያለው ግንኙነት በትክክል አልተዘጋጀም። እባክዎ ለፊንላይን ያሳውቁ።'},
    "fayda.reason.unknown_error": {"en": 'Fayda is not answering right now. Please try again later.', "am": 'ፋይዳ አሁን እየመለሰ አይደለም። እባክዎ ቆይተው ይሞክሩ።'},
    "fayda.reason.no_fin": {"en": 'Fayda did not send a Fayda number for this person.', "am": 'ፋይዳ የዚህን ሰው የፋይዳ ቁጥር አልላከም።'},
    "fayda.reason.expired": {"en": 'The sign-in took too long. Please start again.', "am": 'መግቢያው ረጅም ጊዜ ወሰደ። እባክዎ እንደገና ይጀምሩ።'},
    "app.messages": {"en": "Messages", "am": "መልዕክቶች"},
    "app.no_messages": {"en": "No messages yet.", "am": "እስካሁን መልዕክት የለም።"},
    "app.report_title": {"en": "My credit report", "am": "የብድር ሪፖርቴ"},
    "app.report_lead": {"en": "Everything a lender could see about you, who has looked, and your rights. Free, any time.",
                        "am": "አበዳሪ ስለእርስዎ ሊያየው የሚችለው ሁሉ፣ ማን እንዳየ እና መብቶችዎ። በነጻ፣ በማንኛውም ጊዜ።"},
    "app.report_fetched": {"en": "Fetched from the lenders on {when}. FINline keeps no copy of your loans.",
                           "am": "{when} ከአበዳሪዎቹ የተገኘ። ፊንላይን የብድሮችዎን ቅጂ አያስቀምጥም።"},
    "app.report_not_credential": {"en": "To show your record to a lender, use the signed copy, not this report.",
                                  "am": "መዝገብዎን ለአበዳሪ ለማሳየት ይህን ሪፖርት ሳይሆን የተፈረመውን ቅጂ ይጠቀሙ።"},
    "app.report_score": {"en": "Score", "am": "ነጥብ"},
    "app.report_loans": {"en": "Loans, as each lender reports them", "am": "ብድሮች፣ እያንዳንዱ አበዳሪ እንደዘገበው"},
    "app.report_loan_line": {"en": "{due} of {total} instalments due: {on_time} on time, {late} late, {unpaid} unpaid",
                             "am": "ከ{total} ክፍያዎች {due} ደርሰዋል፦ {on_time} በሰዓቱ፣ {late} ዘግይተው፣ {unpaid} ያልተከፈሉ"},
    "app.report_longest": {"en": "Longest delay: {days} days", "am": "ረጅሙ መዘግየት፦ {days} ቀናት"},
    "app.report_disputes": {"en": "My disputes", "am": "ቅሬታ ያቀረብኩባቸው"},
    "app.report_dispute_open": {"en": "Waiting for {lender}. Answer due {when}", "am": "{lender}ን በመጠበቅ ላይ። መልስ እስከ {when}።"},
    "app.report_dispute_done": {"en": "{lender} answered: {answer}", "am": "{lender} መለሰ፦ {answer}"},
    "app.report_complaints": {"en": "My complaints", "am": "አቤቱታዎቼ"},
    "app.report_consents": {"en": "Every consent I gave", "am": "የሰጠኋቸው ፈቃዶች ሁሉ"},
    "app.report_rights": {"en": "My rights", "am": "መብቶቼ"},
    "app.report_download": {"en": "Download", "am": "አውርድ"},
    "app.report_print": {"en": "Print or save as PDF", "am": "አትም ወይም በPDF አስቀምጥ"},
    "app.report_none": {"en": "None", "am": "የለም"},
    "app.report_case": {"en": "Case {id}", "am": "ጉዳይ {id}"},
    "app.report_case_due": {"en": "Answer due {when}", "am": "መልስ እስከ {when}"},
    "app.report_consent_until": {"en": "{status} · until {until}", "am": "{status} · እስከ {until}"},
    "app.consent_pending": {"en": "Waiting for you", "am": "እርስዎን በመጠበቅ ላይ"},
    "app.consent_active": {"en": "Active", "am": "ንቁ"},
    "app.consent_revoked": {"en": "Withdrawn or refused", "am": "የተነሳ ወይም ያልተፈቀደ"},
    "app.consent_expired": {"en": "Ended", "am": "ያበቃ"},
    "app.case_open": {"en": "Open", "am": "ክፍት"},
    "app.case_in_progress": {"en": "Being handled", "am": "በሂደት ላይ"},
    "app.case_closed": {"en": "Closed", "am": "የተዘጋ"},
    "app.right_see": {"en": "See your record and everyone who looked at it, any time, free.",
                      "am": "መዝገብዎን እና ያዩትን ሁሉ በማንኛውም ጊዜ በነጻ ይመልከቱ።"},
    "app.right_dispute": {"en": "Dispute any entry. The lender must answer within 5 working days; until then it is left out of your score.",
                          "am": "ማንኛውንም መረጃ ይቃወሙ። አበዳሪው በ5 የሥራ ቀናት ውስጥ መመለስ አለበት፤ እስከዚያ ከነጥብዎ ውጭ ይሆናል።"},
    "app.right_withdraw": {"en": "Withdraw any consent at any time.", "am": "ማንኛውንም ፈቃድ በማንኛውም ጊዜ ያንሱ።"},
    "app.right_lock": {"en": "Lock your record so no lender can even ask. Unlocking takes 24 hours.",
                       "am": "ማንም አበዳሪ መጠየቅ እንዳይችል መዝገብዎን ይቆልፉ። መክፈት 24 ሰዓት ይወስዳል።"},
    "app.right_review": {"en": "If a lender refuses you, ask for a person there to review the decision.",
                         "am": "አበዳሪ ውድቅ ካደረገዎት፣ ውሳኔውን አንድ ሰው እንዲገመግመው ይጠይቁ።"},
    "app.right_complain": {"en": "Complain about FINline or a lender. You get a case number and an answer within 10 working days.",
                           "am": "ስለ ፊንላይን ወይም ስለ አበዳሪ አቤቱታ ያቅርቡ። የጉዳይ ቁጥር እና በ10 የሥራ ቀናት ውስጥ መልስ ያገኛሉ።"},
    # The same reasons when they raised the score.
    "reason_up.REPAID_LOANS": {"en": "Loans repaid in full", "am": "ሙሉ በሙሉ የተከፈሉ ብድሮች"},
    "reason_up.LOANS_REPAID": {"en": "Loans repaid in full", "am": "ሙሉ በሙሉ የተከፈሉ ብድሮች"},
    "reason_up.ON_TIME_SHARE": {"en": "Payments made on time", "am": "በጊዜው የተፈጸሙ ክፍያዎች"},
    "reason_up.LONGEST_DELAY": {"en": "No payment was very late", "am": "በጣም የዘገየ ክፍያ የለም"},
    "reason_up.LONGEST_DELAY_DAYS": {"en": "No payment was very late", "am": "በጣም የዘገየ ክፍያ የለም"},
    "reason_up.LAST_LOAN_DELAY_DAYS": {"en": "The most recent loan was paid on time", "am": "የቅርብ ጊዜው ብድር በጊዜው ተከፍሏል"},
    "reason_up.RECENT_AVG_DELAY_DAYS": {"en": "Recent loans were paid on time", "am": "የቅርብ ጊዜ ብድሮች በጊዜው ተከፍለዋል"},
    "reason_up.RECENCY": {"en": "Recent borrowing or repayment", "am": "በቅርብ ጊዜ የተወሰደ ወይም የተከፈለ ብድር አለ"},
    "reason_up.DAYS_SINCE_LAST_ACTIVITY": {"en": "Recent borrowing or repayment", "am": "በቅርብ ጊዜ የተወሰደ ወይም የተከፈለ ብድር አለ"},
    "reason_up.OPEN_LOANS": {"en": "Few loans open at once", "am": "በአንድ ጊዜ የተከፈቱ ብድሮች ጥቂት ናቸው"},
    "reason_up.CURRENTLY_OVERDUE": {"en": "Nothing overdue now", "am": "አሁን ጊዜው ያለፈበት ክፍያ የለም"},
    "reason_up.LARGEST_LOAN_REPAID": {"en": "Larger loans repaid in full", "am": "ትላልቅ ብድሮች ሙሉ በሙሉ ተከፍለዋል"},
}


# Machine drafts, made with an open model (tools/translate/), fill the gaps in the demo only. A real
# borrower sees a draft never: only text a native speaker approved, else English. create_app turns
# drafts on for the demo and off otherwise (one app per process, so a module setting is enough).
DRAFTS: dict[str, dict[str, str]] = {}
SHOW_DRAFTS = False


def show_drafts(on: bool) -> None:
    global SHOW_DRAFTS
    SHOW_DRAFTS = bool(on)


def _text(key: str, lang: str) -> str:
    entry = TEXT[key]
    if lang in entry:
        return entry[lang]
    if SHOW_DRAFTS and key in DRAFTS.get(lang, {}):
        return DRAFTS[lang][key]
    return entry["en"]


def t(key: str, lang: str = "en", **values) -> str:
    return _text(key, lang).format(**values)


def labels(page: str, lang: str = "en") -> dict[str, str]:
    """Every label for one page, in one language (English where a line is not written yet).
    Blanks such as {score} are left for the page to fill."""
    prefix = f"{page}."
    out = {k[len(prefix):]: _text(k, lang) for k in TEXT if k.startswith(prefix)}
    out.update({k: _text(k, lang) for k in TEXT if k.split(".")[0] in ("band", "status", "field")})
    return out


def reason_phrase(code: str, lang: str = "en", points: int = -1) -> str:
    """A plain phrase for a score reason code, in the person's language where written. Points
    above zero mean the reason raised the score, and it is worded that way."""
    key = f"reason{'_up' if points > 0 else ''}.{code}"
    return t(key, lang) if key in TEXT else code.replace("_", " ").lower()


def refusal_notice(lender: str, codes: list[str], lang: str = "en") -> str:
    if not codes:
        return t("notice.refused_clean", lang, lender=lender)
    sep = "፤ " if lang == "am" else "; "
    return t("notice.refused", lang, lender=lender, reasons=sep.join(reason_phrase(c, lang) for c in codes))


# ---- languages, the way telebirr does it ---------------------------------------------------------
# The person picks a language once from a menu that shows each language in its own script, so the menu
# itself needs no translation, and the choice is stored. Every text then comes from that language's
# templates. As in Singapore (Singpass, SG Translate) and India (Bhashini): a machine draft first, then a
# native speaker corrects and approves every text in one spreadsheet, and only approved text reaches a
# real borrower. A wrong word in a consent message can harm someone.
MENU_ORDER = ("am", "om", "ti", "so", "en")
LANGUAGE_MENU = "\n".join(f"{i}. {LANGUAGES[code]}" for i, code in enumerate(MENU_ORDER, start=1))


def language_from_menu(choice: str) -> str | None:
    return MENU_ORDER[int(choice) - 1] if choice.isdigit() and 1 <= int(choice) <= len(MENU_ORDER) else None


# Translations supplied by native speakers live in one file per language, outside the code:
# finline/translations/<code>.json, {"key": "text"}. See export_sheet and import_sheet below.
import json as _json
import re as _re
from pathlib import Path as _Path

TRANSLATIONS = _Path(__file__).with_name("translations")
_BLANK = _re.compile(r"{(\w+)}")


SAMPLE = {"lender": "Commercial Bank", "purpose": "loan", "months": 12, "date": "Hidar 26, 2019 E.C.",
          "when": "Hidar 26, 2019 E.C.", "days": 7, "code": "123456", "pin": "123456", "reasons": "late payments",
          "n": 3, "pct": 86, "score": 72, "until": "Hidar 26, 2019 E.C.", "case": "AB12CD34EF", "next": "...",
          "by": "2027-01-20", "names": "Bank B", "paid": 2, "total": 3}


def problem(key: str, text: str) -> str | None:
    """Why a translated text cannot be used, or None. The same checks for a native speaker's sheet and a
    machine draft: every blank such as {lender} kept and none added; menu lines kept; every phone
    screen fits a basic phone with typical values filled in."""
    if key not in TEXT:
        return f"unknown key {key!r}"
    want, got = set(_BLANK.findall(TEXT[key]["en"])), set(_BLANK.findall(text))
    if want != got:
        return f"keep exactly these blanks: {', '.join('{' + b + '}' for b in sorted(want)) or 'none'}"
    try:
        shown = text.format(**{b: SAMPLE.get(b, "x") for b in got})
    except (IndexError, KeyError, ValueError):
        return "stray { or } in the text"
    if key.startswith("menu."):
        english = TEXT[key]["en"]
        if english.count("\n") != text.count("\n"):
            return f"keep the {english.count(chr(10)) + 1} lines of the phone screen"
        if len(shown) > screen_limit(shown):
            return f"{len(shown)} characters; a basic phone shows {screen_limit(shown)}"
    return None


def load_translations(directory: "str | _Path" = TRANSLATIONS) -> int:
    """Merge the approved translation files into TEXT, and the machine drafts (drafts/<code>.json) into
    DRAFTS. Texts that fail the checks are left out. Returns how many approved texts were loaded."""
    n = 0
    for f in sorted(_Path(directory).glob("*.json")):
        lang = f.stem
        if lang not in LANGUAGES or lang == "en":
            continue
        for key, text in _json.loads(f.read_text(encoding="utf-8")).items():
            if isinstance(text, str) and text.strip() and problem(key, text) is None:
                TEXT[key][lang] = text
                n += 1
    for f in sorted((_Path(directory) / "drafts").glob("*.json")):
        lang = f.stem
        if lang not in LANGUAGES or lang == "en":
            continue
        for key, d in _json.loads(f.read_text(encoding="utf-8")).items():
            text = d.get("text") if isinstance(d, dict) else None
            if text and d.get("usable", True) and problem(key, text) is None:
                DRAFTS.setdefault(lang, {})[key] = text
                DRAFT_NOTES.setdefault(lang, {})[key] = d
    return n


DRAFT_NOTES: dict[str, dict[str, dict]] = {}


def _where(key: str, lang: str) -> str:
    if key.startswith("menu."):
        return f"phone screen: at most {SCREEN_OTHER if lang in ('am', 'ti') else SCREEN_LATIN} characters"
    if key.startswith(("message.", "notice.")):
        return "text message: keep it short"
    return "web page or app"


def export_sheet(lang: str) -> str:
    """A spreadsheet (CSV) for a translator: every text in English, the Amharic draft beside it, where it
    is shown, the blanks to keep, and an empty column to fill in."""
    import csv
    import io
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["key", "english", "amharic_draft", "translation", "shown_on", "keep_these_blanks",
                "machine_draft", "machine_draft_back_to_english"])
    for key, v in TEXT.items():
        note = DRAFT_NOTES.get(lang, {}).get(key, {})
        w.writerow([key, v["en"], v.get("am", ""), v.get(lang, ""), _where(key, lang),
                    " ".join("{" + b + "}" for b in sorted(set(_BLANK.findall(v["en"])))),
                    DRAFTS.get(lang, {}).get(key, ""), note.get("back_to_english", "")])
    return out.getvalue()


def import_sheet(lang: str, sheet: str, directory: "str | _Path" = TRANSLATIONS) -> dict:
    """Check a filled-in sheet and, only if every row passes, save it and use it at once.
    Checks: the language is one of ours; every blank such as {lender} is kept, and no new one added;
    every phone-menu text fits a basic phone in this language with typical values filled in."""
    import csv
    import io
    if lang not in LANGUAGES or lang == "en":
        raise ValueError(f"Pick one of: {', '.join(k for k in LANGUAGES if k != 'en')}.")
    accepted, problems = {}, []
    for n, row in enumerate(csv.DictReader(io.StringIO(sheet)), start=2):
        key, text = (row.get("key") or "").strip(), (row.get("translation") or "").strip()
        if not text:
            continue
        why = problem(key, text)
        if why:
            problems.append(f"Line {n} ({key}): {why}.")
            continue
        accepted[key] = text
    if problems:
        return {"saved": 0, "problems": problems}
    directory = _Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    f = directory / f"{lang}.json"
    current = _json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    current.update(accepted)
    f.write_text(_json.dumps(current, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    for key, text in accepted.items():
        TEXT[key][lang] = text
    return {"saved": len(accepted), "problems": [], "still_missing": len(missing()[lang])}


def drafts_waiting() -> dict[str, int]:
    """Machine drafts a native speaker has not yet approved, per language."""
    return {lang: sum(1 for k in d if lang not in TEXT[k]) for lang, d in DRAFTS.items()}


def missing() -> dict[str, list[str]]:
    """Which texts each language still needs a native speaker's approved text for."""
    return {lang: [k for k, v in TEXT.items() if lang not in v] for lang in LANGUAGES if lang != "en"}


# ----------------------------------------------------------------------------- Ethiopian calendar
MONTHS_AM = ["መስከረም", "ጥቅምት", "ኅዳር", "ታኅሣሥ", "ጥር", "የካቲት", "መጋቢት", "ሚያዝያ", "ግንቦት", "ሰኔ", "ሐምሌ", "ነሐሴ", "ጳጉሜን"]
MONTHS_EN = ["Meskerem", "Tikimt", "Hidar", "Tahsas", "Tir", "Yekatit", "Megabit", "Miazia", "Ginbot", "Sene",
             "Hamle", "Nehase", "Pagume"]


def to_ethiopian(d: date) -> tuple[int, int, int]:
    """Gregorian date -> (year, month, day) in the Ethiopian calendar."""
    a = (14 - d.month) // 12
    y, m = d.year + 4800 - a, d.month + 12 * a - 3
    jdn = d.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    r = (jdn - 1723856) % 1461
    n = r % 365 + 365 * (r // 1460)
    year = 4 * ((jdn - 1723856) // 1461) + r // 365 - r // 1460
    return year, n // 30 + 1, n % 30 + 1


def ethiopian_month_days(year: int, month: int) -> int:
    """Days in an Ethiopian month: 30, except Pagume (the 13th), which has 6 in a leap year and 5 otherwise.
    A year is a leap year when it leaves 3 after dividing by 4 (2015 E.C. was one, 2019 E.C. is the next)."""
    if month == 13:
        return 6 if year % 4 == 3 else 5
    return 30


def from_ethiopian(year: int, month: int, day: int) -> date:
    """(year, month, day) in the Ethiopian calendar -> Gregorian date. The inverse of to_ethiopian, through the
    Julian day number. Raises ValueError for a day that does not exist (month 14, day 31, Pagume 6 in a common year)."""
    if not 1 <= month <= 13:
        raise ValueError(f"month {month} does not exist: the Ethiopian calendar has 13 months")
    if not 1 <= day <= ethiopian_month_days(year, month):
        if month == 13:
            raise ValueError(f"Pagume has {ethiopian_month_days(year, 13)} days in {year} E.C.")
        raise ValueError("an Ethiopian month has 30 days")
    jdn = 1723856 + 365 * year + year // 4 + 30 * (month - 1) + day - 1
    a = jdn + 32044
    b = (4 * a + 3) // 146097
    c = a - 146097 * b // 4
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return date(100 * b + d - 4800 + m // 10, m + 3 - 12 * (m // 10), e - (153 * m + 2) // 5 + 1)


def show_when(timestamp: str | None, lang: str = "en") -> str | None:
    """A stored UTC time, shown as its date in Addis Ababa (UTC+3, no summer time), in the Ethiopian calendar."""
    if not timestamp:
        return None
    from datetime import datetime, timedelta
    return show_date((datetime.fromisoformat(timestamp) + timedelta(hours=3)).date(), lang)


def show_date(d: date, lang: str = "en") -> str:
    """For people: Ethiopian calendar in Amharic, both calendars otherwise."""
    year, month, day = to_ethiopian(d)
    if lang == "am":
        return f"{MONTHS_AM[month - 1]} {day} ቀን {year} ዓ.ም"
    return f"{d.isoformat()} ({MONTHS_EN[month - 1]} {day}, {year} E.C.)"


load_translations()

if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "export":
        sys.stdout.write(export_sheet(args[1]))
    elif len(args) == 3 and args[0] == "import":
        print(_json.dumps(import_sheet(args[1], _Path(args[2]).read_text(encoding="utf-8")), indent=1, ensure_ascii=False))
    else:
        print("python -m finline.i18n export om > om.csv      then, filled in:   python -m finline.i18n import om om.csv")
        sys.exit(2)
