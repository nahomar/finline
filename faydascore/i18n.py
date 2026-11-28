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
PRODUCT = {"en": "FaydaScore", "am": "ፋይዳ ስኮር"}

TEXT: dict[str, dict[str, str]] = {
    "menu.title": dict(PRODUCT),
    "menu.no_request": {
        "en": "No lender is asking to see your record.\n8. Fraud alert\n9. Lock my record\n0. Unlock my record",
        "am": "ምንም አበዳሪ አልጠየቀም።\n8. የማጭበርበር ማንቂያ\n9. መዝገቤን ቆልፍ\n0. መዝገቤን ክፈት"},
    "menu.ask": {
        "en": "{lender} asks to see your repayment record for: {purpose}.\n1. Agree\n2. Refuse\n9. Lock my record",
        "am": "{lender} መዝገብዎን ለማየት ይጠይቃል። ምክንያት፦ {purpose}\n1. እስማማለሁ\n2. አልስማማም\n9. ቆልፍ"},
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
    # Sent when a lender refuses after using FaydaScore (as US law requires of lenders there).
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
    "me.wallet_choose": {"en": "Choose what to share. The lender can check that FaydaScore signed it.",
                         "am": "ምን እንደሚያጋሩ ይምረጡ። አበዳሪው ፋይዳ ስኮር እንደፈረመው ማረጋገጥ ይችላል።"},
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
    "me.complain_service": {"en": "FaydaScore itself", "am": "ፋይዳ ስኮር ራሱ"},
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


def t(key: str, lang: str = "en", **values) -> str:
    entry = TEXT[key]
    return entry.get(lang, entry["en"]).format(**values)


def labels(page: str, lang: str = "en") -> dict[str, str]:
    """Every label for one page, in one language (English where a line is not written yet).
    Blanks such as {score} are left for the page to fill."""
    prefix = f"{page}."
    out = {k[len(prefix):]: v.get(lang, v["en"]) for k, v in TEXT.items() if k.startswith(prefix)}
    out.update({k: v.get(lang, v["en"]) for k, v in TEXT.items() if k.split(".")[0] in ("band", "status")})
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


def missing() -> dict[str, list[str]]:
    """Which texts each language still needs."""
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
