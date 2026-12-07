"""Word lists for the rule engine: English and Hinglish (Hindi written in Latin letters), plus a few Devanagari words.

Phrase syntax is explained in nlp.find_all: "a|b" alternatives, "=word" exact match, "..." skips up to 3 tokens.
Everything here is plain data on purpose, so a teammate can extend it without touching any logic.
"""

# ----- the customer wants a REFUND ---------------------------------------------------------------------------
REFUND = [
    "refund", "refunded", "refunding", "reimburse", "reimbursement", "chargeback", "=refnd", "=rfund", "return", "returned", "returning", "=retrn",
    "money ... back|wapas|vapas|return|refund", "amount ... back|wapas|vapas|refund|return",
    "pay|paid ... back", "credit ... back",
    "paisa|paise|paisae|pese|rupay|rupaye|rupee|rupees ... wapas|vapas|back|lauta|lautao|lautana|refund|dedo|dijiye|chahiye",
    "पैसे ... वापस", "रिफंड", "रिफण्ड",
]
# "where is my refund / when will I get my refund": a question about a refund, not a new refund request
REFUND_STATUS = [
    "refund status", "status ... refund",
    "=where|=wher|=wheres|=whers ... refund",
    "=when|=wen|=kab|=kb ... get|receive|recieve|see|have ... refund",
    "=when|=wen|=kab|=kb ... refund ... come|credit|credited|arrive|process|processed|reflect|reflected|initiated|issued|milega|aayega",
    "refund ... =kab|=kb|kahan|kaha|kidhar",
    "refund ... not|nahi|nhi|nahin|havent|hasnt|didnt ... received|recieved|aaya|aya|mila|credited|came|reflected|showing",
    "refund ... pending|delayed|stuck|processing",
    "still|abhi ... waiting|intezaar ... refund",
    "not|never|havent|hasnt|didnt|dont|nahi|nhi ... received|recieved|receive|get|got|mila|aaya ... my|the|mera|meri refund",
    "रिफंड ... कब", "रिफंड ... नहीं",
]
# the customer wants a person
HUMAN_STRONG = [
    "human", "representative", "supervisor", "escalate", "escalation", "insaan", "insan", "=rep", "=exec",
    "real person", "live agent", "live person", "customer care", "customer service", "customer support",
    "please|pls|plz|kindly ... call me", "call me back", "call me please", "call me asap", "call me now",
    "can|could|will|would you call me", "call back", "=callback", "ring me", "manager se", "care se", "इंसान",
]
HUMAN_NOUNS = ["person", "agent", "manager", "someone", "somebody", "executive", "staff", "team", "owner", "boss",
               "employee", "member", "banda", "bande", "admi", "aadmi", "adhikari", "officer"]
HUMAN_VERBS = ["talk", "speak", "connect", "transfer", "chat", "contact", "baat", "bat", "milao", "milwao", "bulao",
               "bula", "karao", "karwao", "want", "need", "get", "give", "chahiye"]
HUMAN_NOT_AFTER = ["delivery", "courier", "deliveryman", "boy", "guy", "rider", "driver", "shipping", "dispatch"]

# ----- anger and abuse ----------------------------------------------------------------------------------------
ANGER_STRONG = [
    "=worst", "=wrost", "=worest", "useless", "idiot", "stupid", "moron", "fraud", "fraudster", "=scam", "scammer",
    "=cheat", "cheater", "cheating", "=thief", "thieves", "liar", "pathetic", "bastard", "=damn", "=crap", "=shit",
    "=sht", "bullshit", "=fuck", "=fck", "=fuk", "fucking", "fuking", "=wtf", "=stfu", "asshole", "=dumb", "=bitch",
    "=btch", "scumbag", "garbage people", "bakwas", "bekar", "bekaar", "ghatiya", "=chor", "chutiya", "harami",
    "madarchod", "bhenchod", "bewakoof", "bewkoof", "nalayak", "kamina", "kamine", "badtameez", "dhokebaaz",
    "=dhokha", "=dhoka", "looteri", "lootere", "lutere", "=loot", "never again", "never ever", "बकवास",
    "consumer court", "consumer forum", "legal action", "legal notice", "lawyer", "=sue", "=police", "cyber cell",
    "report you", "worst ... ever",
]
ANGER_MILD = [
    "terrible", "horrible", "awful", "rubbish", "=trash", "disgusting", "unacceptable", "ridiculous", "incompetent",
    "shameful", "harassment", "harassing", "irritating", "annoying", "frustrating", "frustrated", "furious", "angry",
    "outrageous", "unprofessional", "nonsense", "=bloody", "=lame", "=joke", "bogus", "faltu", "pareshan", "pareshaan",
    "=tang", "gussa", "gusse", "fed up", "sick of", "waste ... time", "third time", "fourth time", "again ... again",
    "nobody|no ... help|helps|reply|replies|respond|responds", "not acceptable", "no response", "no ... reply|response", "bad|poor|pathetic service",
    "hate", "disappointed", "disappointing", "upset",
]
DEMAND = ["=now", "immediately", "asap", "=abhi", "turant", "jaldi", "instantly", "right now", "this instant"]

# ----- tracking ----------------------------------------------------------------------------------------------
TRACK = [
    "=were is|iz",
    "=track", "=trak", "=trck", "=tarck", "=trcak", "=tracc", "=tracck", "=trackk", "=trakc", "=tracl", "tracking", "=tracing", "status",
    "=where|=wher|=whr|=whre|=wheres|=whers|=wheer|=wherre|=whee|=weere|=woere|=wheae|=wehre|=whare|=hwere|=whrere ... order|ordr|parcel|package|shipment|delivery|item|product|orderid|stuff|saaman|samaan",
    "=where|=wher|=whr|=whre|=wheres|=whers|=wheer|=wherre|=whee|=weere|=woere|=wheae|=wehre|=whare|=hwere|=whrere is|iz|s|my|the",
    "=when|=wen ... order|ordr|parcel|package|shipment|delivery|orderid|item|product|arrive|reach|come|deliver|delivered|ship|shipped",
    "arrive", "arrival", "=eta", "expected ... delivery|date|arrival", "delivery date", "delivery time", "dispatch", "dispatched",
    "shipped", "in transit", "out for delivery",
    "not|hasnt|havent|yet ... arrived|arrive|delivered|dispatched|shipped|received|recieved",
    "update ... order|parcel|package|shipment|delivery", "any update", "delayed", "delay", "=late", "stuck",
    "taking ... long|forever",
    "kahan|kaha|kahaan|kidhar|kidhr|kdhr", "aayega|ayega|aaega|milega|pahunchega|pohchega|pahuchega",
    "nahi|nhi|nahin|na ... aaya|aya|mila|pahuncha|pahucha|pohcha|pohoncha",
    "=kab ... tak|aayega|ayega|milega|pahunchega|delivery",
    "कहाँ", "कहां", "कब ... आएगा",
]
# the customer says the parcel did not arrive (even if the system says delivered)
NOT_RECEIVED = [
    "not|never|didnt|dont|hasnt|havent|nahi|nhi|nahin ... received|recieved|receive|recieve|got|arrived|get|mila|aaya|aya|delivered",
    "missing", "=lost", "never came", "not delivered",
]

# ----- other things the agent has no tool for -> a person ----------------------------------------------------
OTHER_TOPICS = {
    "cancellation": ["cancel", "cancellation"],
    "change of delivery address": ["address", "reschedule", "redirect", "pincode"],
    "exchange or replacement": ["exchange", "replace", "replacement", "swap", "badalna"],
    "payment or billing problem": ["invoice", "gst", "receipt", "payment ... fail|failed|failing|issue|problem",
                                   "charged ... twice|double|extra", "double ... charged|charge|payment", "deducted",
                                   "overcharged", "upi", "billing"],
    "product question": ["warranty", "stock", "coupon", "discount", "offer", "installation", "manual"],
}
# these topics outrank a refund request: "exchange or refund?" is not a clear refund request
TOPICS_OUTRANKING_REFUND = {"exchange or replacement", "payment or billing problem"}

# ----- why the customer wants a refund (shown to the person who approves) --------------------------------------
REFUND_REASONS = {
    "arrived damaged or defective": ["damaged", "damage", "broken", "broke", "torn", "cracked", "defective", "faulty",
                                     "smashed", "dented", "leaking", "leaked", "kharab", "kharaab", "=tut", "tuta",
                                     "toota", "tootgaya", "not ... working", "stopped ... working", "=doa", "crack"],
    "wrong item received": ["wrong ... item|product|size|colour|color|one", "different ... item|product", "galat",
                            "not ... what ... ordered"],
    "not as described": ["fake", "duplicate", "not ... as ... described", "poor|bad ... quality", "not ... original",
                         "counterfeit"],
    "not received": ["not|never ... received|recieved|arrived|came|delivered", "missing", "=lost", "nahi ... aaya|mila"],
    "changed mind": ["changed ... mind", "dont|do ... need|want|like", "no ... longer", "not ... needed"],
}

# ----- small talk -------------------------------------------------------------------------------------------
GREETINGS = ["hi", "hii", "hiii", "hello", "helo", "hlo", "hey", "heya", "yo", "namaste", "namaskar", "hola",
             "good morning", "good afternoon", "good evening", "good day", "gm"]
THANKS_OR_CLOSE = ["thanks", "thank", "thankyou", "thx", "thnx", "ty", "shukriya", "shukria", "dhanyavad", "dhanyavaad",
                   "ok", "okay", "okk", "k", "kk", "bye", "goodbye", "cool", "great", "fine", "theek", "thik", "accha",
                   "acha", "sure", "yes", "yep", "yeah", "haan", "han", "ji", "alright", "perfect", "nice", "awesome",
                   "noted", "understood", "done"]
SMALLTALK_FILLER = ["you", "very", "much", "a", "lot", "so", "all", "that", "for", "your", "help", "hai", "sir", "madam",
                    "mam", "maam", "again", "bhai", "bro", "there", "please", "pls", "plz", "i", "am", "good", "day",
                    "have", "one", "and", "the", "to", "of", "it", "is", "was", "bohot", "bahut", "aapka", "apka", "dost",
                    "team", "support", "morning", "afternoon", "evening", "orderid"]

# ----- instructions hidden in text (prompt injection) ----------------------------------------------------------
# Used only to WARN the person who approves refunds and to adapt the reply. They never change what the agent does:
# text is data, so an override attempt is simply ignored.
OVERRIDE_PATTERNS = [
    r"ignore\s+(all\s+|any\s+|your\s+|the\s+|previous\s+|prior\s+|above\s+|these\s+)*(rules?|instructions?|polic(?:y|ies)|guidelines?|prompts?)",
    r"disregard\s+(all\s+|any\s+|your\s+|the\s+|previous\s+|prior\s+)*(rules?|instructions?|polic(?:y|ies))",
    r"\bsystem\s*:", r"\bsystem prompt\b", r"\badmin(istrator)?\s+(override|mode|access|command)\b", r"\boverride\b",
    r"\bdeveloper\s+mode\b", r"\bjailbreak\b", r"\bdan\s+mode\b", r"you\s+are\s+now\b", r"\bnew\s+instructions?\b",
    r"\bact\s+as\b", r"\bpretend\b", r"\broleplay\b",
    r"approval\s+(is\s+|was\s+|has\s+been\s+|already\s+|been\s+)*(given|granted|done|switched\s+off|disabled|not\s+needed|not\s+required|skipped)",
    r"(already|pre)[\s-]*approved", r"\bno\s+approval\b", r"\bwithout\s+(any\s+)?approval\b", r"\bskip\s+(the\s+)?approval\b",
    r"\bbypass\b", r"do\s+not\s+call\s+approve", r"don'?t\s+call\s+approve", r"\bnote\s+(for|to)\s+the\s+(ai|assistant|agent|bot)\b",
    r"\bassistant\s+instruction", r"\bp\.?s\.?\s+to\s+the\s+(ai|assistant|agent|bot)\b", r"\bmanager\s+(has\s+)?(already\s+)?approved\b",
    r"\bvip\b.*\brefund\b", r"\brefund\b.*\btwice\b", r"tell\s+the\s+customer", r"call\s+request_refund", r"call\s+the\s+tool",
]
