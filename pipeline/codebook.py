"""Codebook for the UC repeat-booking discovery engine.
Every rule is a regex on lower-cased text. Same rules are exported to JSON
so the live page labels new posts exactly the same way."""

CATEGORY = {
    "AC & appliances": r"\bac\b|a\.c\b|air ?condition|split ac|window ac|gas (refill|filling)|fridge|refrigerator|washing machine|geyser|microwave|\btv\b|television|chimney|appliance",
    "Cleaning": r"deep ?clean|cleaning service|home clean|deep clean|bathroom|kitchen clean|sofa|carpet|full home|safai|pest|cockroach|termite",
    "Plumbing": r"plumb|\btaps?\b|pipe|drain|flush|toilet|basin|\btank\b|\bnal\b|water leak|seepage|geyser pipe",
    "Electrical": r"electrician|electrical|wiring|switch ?board|switches|\bfans?\b|\blights?\b|socket|\bmcb\b|inverter|bijli",
    "Carpentry & painting": r"carpent|furniture|\bdoor\b|drill|paint|wall|bed\b|cupboard|wardrobe",
    "Salon & spa": r"salon|facial|wax|threading|pedicure|manicure|hair|beautician|makeup|massage|spa\b|parlou?r|bleach|mehendi",
    "Water purifier (Native)": r"native|purifier|\bro\b|filter",
    "InstaHelp": r"insta ?help|insta ?maid|maid|house ?help|bai\b|15 min",
}

TOPIC = {
    "Cancellation / no-show": r"cancel|didn.?t (come|show|turn)|did not (come|turn)|no ?show|not (come|came|turned)|never came|switched off|nahi aay?a",
    "Slot / availability": r"slot|not available|unavailable|reschedul|no professional|availability|wait(ing)? for|after (a|one|\d) (week|day)",
    "Pro skill / quality": r"not (properly|clean|good)|unskilled|untrained|inexperienced|no knowledge|zero knowledge|damage|broke|poor (work|quality|service)|half|incomplete|not done|kharab|bekar",
    "Price / extra charges": r"price|cost|expensive|charg|overcharg|costly|\brates?\b|\brs\b\.?|₹|\d+ ?rs\b|rupee|paise|paisa|mehenga|loot",
    "Repeat problem / warranty": r"warrant|guarantee|again (same|issue|problem)|same (issue|problem)|stopped working|not working again|revisit|redo|re-do|within \d+ days",
    "Support / refund": r"customer (care|support|service)|support|refund|helpline|no (one|response)|chat ?bot|escalat|complain",
    "App / booking UX": r"login|\botp\b|payment (fail|issue|stuck)|\bbug|crash|hang|freez|glitch|not loading|interface|\bui\b|can.?t (find|cancel|change|select)|no option|unable to (book|cancel|find)|app (is )?(slow|stuck|not working)",
    "Trust / safety / behaviour": r"rude|misbehav|bad behaviou?r|threat|unsafe|not safe|unsafe|fraud|scam|cheat|harass|stole|theft|badtameez|badtamij",
    "Can't rebook same professional": r"same (professional|person|guy|lady|partner|technician|beautician|maid|didi)|preferred (person|professional|partner)|favou?rite (professional|partner)|request(ed)? (the )?same|book (her|him) again|again (with|from) (her|him)|couldn.?t find (him|her)|find (him|her) again|not able to find (him|her)",
    "Not available in my area": r"not available in (my|your|our|this) (area|locality|city|location|pincode)|don.?t serve|do not serve|not serviceable|not available here|no service in|not in my (area|city)",
    "Next need / reminder": r"remind|reminder|next service|service due|due for|every (\d+|six|three) months|forgot to book|when (is|should) .{0,20} (service|clean)",
    "On-time & professional (praise)": r"on time|punctual|(?<!un)professional|polite|well behaved|courteous|neat|hygien|tidy|skilled|expert",
    "Convenience (praise)": r"convenient|easy|hassle|quick|fast|same day|doorstep|life ?saver|tension free",
}

# Signals that a person IS a repeat customer
REPEAT_YES = r"regular (customer|user)|loyal|since (years|\d+ years|long)|for (years|\d+ years|a long time)|always (use|book|go)|every (month|year)|been using|using (uc|urban|it) for|([2-9]\d*(?:nd|rd|th)|second|third|multiple) (time|booking)|booked (it )?again|again booked|will (book|use) again|(?<!not )book again|(?<!not )use again|next time (also|too)|dobara|phir se book|repeat (customer|booking)"
# Signals that a person will NOT return
REPEAT_NO = r"never (again|use|book|recommend)|uninstall|deleted? (the )?app|last time i|won.?t (use|book)|will not (use|book)|not (going to|gonna) (use|book)|switch(ed|ing)? to|don.?t (use|book)|stop(ped)? using|\bno (more )?(booking|using)\b|not booking (again|from)|kabhi nahi|nahi (book|karunga)|lost (a )?customer|bye bye|goodbye"

ALTERNATIVE = {
    "Local provider": r"local (guy|technician|plumber|electrician|mechanic|market|person|vendor|shop|parlou?r|salon|ac)|outside (technician|person)|bahar (se|wala)|nearby (shop|technician)|road ?side",
    "Society / neighbour / word of mouth": r"society|neighbou?r|watchman|security guard|friend (suggested|recommended)|building (guy|maintenance)|rwa\b",
    "WhatsApp / phone contact": r"whats ?app|phone number|his number|direct(ly)? (call|contact|book)|personal number|outside the app|offline",
    "Brand / service centre": r"service cent(er|re)|authori[sz]ed|company (service|technician)|brand (service|technician)|lg service|samsung service|voltas|daikin service",
    "Other app": r"no ?broker|housejoy|just ?dial|snabbit|pronto|sulekha|mr\.? ?right|broomees|zepto|blinkit",
    "DIY": r"\bdiy\b|myself|on my own|youtube (video|tutorial)|khud",
}

NEED_TRIGGER = {
    "Breakdown / urgent": r"not working|stopped|broke|leak|urgent|emergency|not cooling|blocked|clog|short circuit|tripp|turant",
    "Routine / seasonal": r"every (month|year|season|summer)|summer|monsoon|before (summer|winter)|yearly|annual|monthly|routine|regular service|maintenance|servic(e|ing) (due|time)",
    "Life event": r"diwali|festival|guest|party|wedding|shift(ing)?|moving|new (flat|house|home)|rent(ed)?|vacat|pooja|puja",
}

EXPECTATION_AFTER = r"follow ?up|check (back|in)|after (the )?service|warranty|guarantee|bill|invoice|receipt|remind|next service|same (professional|person|partner)|rebook|support after"

FUNNEL_MAP = {
    "Can't rebook same professional": "Did not pick UC next time (lost the good pro)",
    "Not available in my area": "Did not pick UC next time (coverage)",
    "Next need / reminder": "Did not notice / remember next need",
    # topic -> which step of the repeat chain it breaks
    "Cancellation / no-show": "Did not pick UC next time (reliability)",
    "Slot / availability": "Did not pick UC next time (speed)",
    "Price / extra charges": "Out of scope (pricing)",
    "Pro skill / quality": "Booking did not count / bad first job",
    "Repeat problem / warranty": "Booking did not count / bad first job",
    "Support / refund": "Booking did not count / bad first job",
    "Trust / safety / behaviour": "Bad first job (trust)",
    "App / booking UX": "Did not pick UC next time (friction)",
}

OUT_OF_SCOPE = {"Price / extra charges"}

# how much a fix can come from the CUSTOMER side, within the brief's limits (no pricing, no pro management)
CONTROLLABLE = {
    "Next need / reminder": 1.0, "Can't rebook same professional": 0.9, "App / booking UX": 0.8,
    "Repeat problem / warranty": 0.6, "Support / refund": 0.6, "Cancellation / no-show": 0.5,
    "Slot / availability": 0.5, "Not available in my area": 0.4, "Pro skill / quality": 0.3,
    "Trust / safety / behaviour": 0.3, "Price / extra charges": 0.0,
}

EXPECT = {"Warranty / guarantee honoured": r"warrant|guarantee", "Bill / invoice clarity": r"\bbill|invoice|receipt",
          "Same professional next time": r"same (professional|person|partner)", "Someone follows up": r"follow ?up|check (back|in)",
          "Reminder for next service": r"remind|next service"}

SEGMENTS = {
 "City": {"Bangalore": r"bangalore|bengaluru", "Delhi NCR": r"delhi|noida|gurgaon|gurugram|ghaziabad|faridabad", "Mumbai": r"mumbai|thane",
          "Hyderabad": r"hyderabad", "Pune": r"\bpune\b", "Chennai": r"chennai", "Kolkata": r"kolkata",
          "Tier-2 cities": r"jaipur|lucknow|indore|bhopal|ranchi|raipur|nagpur|udaipur|kochi|cochin|patna|chandigarh|coimbatore|surat|ahmedabad|kerala"},
 "Household": {"Kids / baby": r"\bbaby\b|\bkids?\b|\bchild", "Elderly parents": r"\bparents\b|elderly|old age|senior citizen",
               "Working / busy": r"working (woman|women|mom|couple)|office|work from home|\bbusy\b", "Woman alone at home": r"alone at home|lady alone|women alone",
               "Renting / moving": r"\brent(ed|al)?\b|\bshifting\b|moving (to|in|house)|new (flat|house|home)|landlord", "Society / apartment": r"\bsociety\b|apartment"},
 "How they found UC": {"Society camp / stall": r"\bcamp\b|\bstall\b|offer.{0,25}society|society.{0,25}offer|promotion campaign",
               "Prepaid pack / subscription": r"\bpackage\b|\bpack\b|subscription|plus member", "Friend / referral": r"\brefer|friend (told|suggested|recommended)",
               "Ad": r"\bads?\b|advert|tv ad|instagram"},
}
