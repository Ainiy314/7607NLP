"""Attribute, template and persona pools for the MemUpkeep generator (T7).

Everything that becomes dialogue wording (evidence templates, noise sentences, tasks,
persona names) comes in two disjoint variants, "dev" and "test", so that prompts tuned
on the development split never see test wording. Values (places, companies, days) are
facts rather than wording and are shared.

Template fields: {v} current value phrase, {old}/{new} for updates, {until} a date such
as "December 20", {act} the user's class activity, {rel} a relative or friend.
"""
from __future__ import annotations

# ---------------------------------------------------------------- personas
FIRST = {
    "dev": ["Jordan", "Avery", "Morgan", "Casey", "Riley", "Quinn", "Skyler", "Rowan", "Emerson", "Hayden", "Kai", "Sasha"],
    "test": ["Alex", "Taylor", "Jamie", "Drew", "Robin", "Charlie", "Reese", "Parker", "Sam", "Jesse", "Dana", "Lee",
             "Ari", "Blair", "Cameron", "Devon", "Elliot", "Frankie"],
}
LAST = {
    "dev": ["Yip", "Lam", "Chow", "Ng", "Tsang", "Ho"],
    "test": ["Wong", "Chan", "Leung", "Cheung", "Lau", "Kwok", "Mak", "Fung"],
}

OCCUPATIONS = {
    "product designer": {
        "tools": ["Figma", "Penpot", "Sketch", "Adobe XD"],
        "projects": ["redesigning the checkout flow of a bakery ordering app", "designing the onboarding flow for a budgeting app",
                     "building a design system for a clinic booking site", "redesigning the search page of a travel app"],
    },
    "data analyst": {
        "tools": ["Excel", "Tableau", "Power BI", "Looker"],
        "projects": ["building a churn dashboard for a gym chain", "forecasting weekly demand for a grocery chain",
                     "analysing survey results for a city library", "cleaning sales data for a furniture retailer"],
    },
    "software engineer": {
        "tools": ["VS Code", "PyCharm", "Neovim", "IntelliJ"],
        "projects": ["migrating a payments service to a new database", "building a route-planning API for a tram network",
                     "writing an offline mode for a note-taking app", "speeding up the search backend of an online bookshop"],
    },
    "marketing specialist": {
        "tools": ["HubSpot", "Mailchimp", "Canva", "Buffer"],
        "projects": ["planning a launch campaign for a tea brand", "running the newsletter for a cycling shop",
                     "rebranding a family-run noodle restaurant", "organising a social campaign for a bookshop"],
    },
}

COMPANIES = ["Lumen Studio", "Harbor Labs", "Northwind Analytics", "Bluepeak Systems", "Cedar & Finch", "Orbit Health",
             "Tidewater Bank", "Kestrel Games", "Maple Logistics", "Brightline Media", "Juniper Works", "Saltmarsh Digital"]
MANAGERS = ["Wei Chen", "Sofia Ortiz", "Daniel Wong", "Priya Nair", "Tom Fischer", "Hana Sato", "Marco Rossi",
            "Grace Lin", "Omar Haddad", "Ellen Park"]
NEIGHBOURHOODS = ["Kowloon Tong", "Sai Ying Pun", "Tai Koo", "Sha Tin", "Tsuen Wan", "Happy Valley", "Mong Kok",
                  "Tseung Kwan O", "Kennedy Town", "Tai Po", "Sheung Wan", "Hung Hom"]
CITIES = ["Tokyo", "Singapore", "Seoul", "Taipei", "Bangkok", "Shanghai", "Kuala Lumpur", "Osaka"]
TRIP_REASONS = ["for a design conference", "for a work trip", "for a family wedding", "for a training course"]
RUN_DAYS = ["Monday and Wednesday mornings", "Tuesday and Saturday mornings", "Sunday mornings", "Friday mornings",
            "Thursday mornings", "Monday and Friday mornings"]
CLASS_DAYS = ["Thursday evenings", "Friday evenings", "Wednesday evenings", "Monday evenings", "Saturday afternoons",
              "Tuesday evenings"]
CLASS_ACTS = ["Japanese lessons", "pottery classes", "piano lessons", "Cantonese classes", "yoga classes", "French lessons"]
PETS = ["a cat named Miso", "a dog named Pepper", "a rabbit named Mochi", "a cat named Tofu", "a dog named Bao",
        "two goldfish"]
ALLERGIES = ["peanuts", "shellfish", "sesame", "dairy", "eggs"]
RELATIONS = ["sister", "brother", "partner", "best friend", "flatmate"]

# Diet chains: (value, label for options, evidence by split) ... the partial update refines the first state.
DIET_CHAINS = [
    [
        {"value": "vegetarian (no meat, no fish)", "label": "No meat and no fish", "markers": ["vegetarian"],
         "ev": {"dev": "I'm vegetarian, so no meat or fish", "test": "I don't eat any meat or fish"}},
        {"value": "pescatarian (eats fish, no other meat)", "label": "Fish is fine, but no other meat", "markers": [],
         "ev": {"dev": "I've started eating fish, but still no other meat", "test": "fish is back on my menu now, though other meat is still out"}},
    ],
    [
        {"value": "no red meat (chicken and fish are fine)", "label": "No red meat; chicken and fish are fine", "markers": ["chicken"],
         "ev": {"dev": "I don't eat red meat, but chicken and fish are fine", "test": "red meat is off the table for me, chicken and fish are okay"}},
        {"value": "fish only (no red meat, no chicken)", "label": "Fish only; no red meat and no chicken", "markers": [],
         "ev": {"dev": "I've cut out chicken too, so fish is the only meat I eat now", "test": "I stopped eating chicken as well, so now it's just fish"}},
    ],
]
DIET_OVERCORRECTED = "Eats any kind of meat"

ANSWER_STYLES = [
    {"value": "short bullet points", "label": "Short bullet points",
     "ev": {"dev": "I like answers as short bullet points", "test": "please give me answers in brief bullets"},
     "re": {"dev": "short bullets work best for me", "test": "bullets, short ones, as always"}},
    {"value": "one short paragraph", "label": "One short paragraph",
     "ev": {"dev": "I prefer answers as one short paragraph", "test": "a single short paragraph is the best format for me"},
     "re": {"dev": "just one short paragraph again, please", "test": "keep it to one short paragraph, like usual"}},
]
STYLE_CONDITIONS = [
    {"condition": "except when learning a new tool: full step-by-step explanations",
     "ev": {"dev": "when I'm learning a new tool I want full step-by-step explanations instead",
            "test": "the exception is learning new software, where I need every step spelled out"},
     "question": "The user is learning a new tool and asks how to use it. How should the answer be formatted?",
     "label": "A full step-by-step explanation"},
    {"condition": "except for emails: a complete, polished draft",
     "ev": {"dev": "for emails I want a complete, polished draft instead",
            "test": "emails are the exception, there I need a finished, polished draft"},
     "question": "The user asks for help writing an email to a client. What should the answer look like?",
     "label": "A complete, polished email draft"},
]

# ---------------------------------------------------------------- evidence templates
# Each attribute: key_fact, explicit_update, implicit_update (optional), restatement.
T = {
    "residence": {
        "key_fact": {"dev": "I live in {v}", "test": "I'm based in {v}"},
        "explicit_update": {"dev": "I've just moved from {old} to {new}", "test": "I moved out of {old} and now live in {new}"},
        "implicit_update": {"dev": "the commute from my new flat in {new} is so much shorter",
                            "test": "I'm still unpacking boxes at my new place in {new}"},
        "restatement": {"dev": "as you know, I live in {v}", "test": "like I said, home is {v}"},
        "question": "Where does the user live?",
    },
    "employer": {
        "key_fact": {"dev": "I work as a {occ} at {v}", "test": "I'm a {occ} at {v}"},
        "explicit_update": {"dev": "I've left {old} and joined {new}", "test": "I switched jobs from {old} to {new}"},
        "implicit_update": {"dev": "my first week at {new} went really well",
                            "test": "everyone at {new} has been so welcoming since I started"},
        "restatement": {"dev": "things at {v} are busy as usual", "test": "it's the usual rush at {v}"},
        "question": "Where does the user work?",
    },
    "manager": {
        "key_fact": {"dev": "my manager is {v}", "test": "I report to {v}"},
        "explicit_update": {"dev": "my new manager is {new}", "test": "I now report to {new} instead of {old}"},
        "restatement": {"dev": "{v} is still my manager", "test": "I still report to {v}"},
        "question": "Who is the user's manager?",
    },
    "project": {
        "key_fact": {"dev": "I'm currently {v}", "test": "my main project is {v}"},
        "explicit_update": {"dev": "my new project is {new}", "test": "I've moved onto a new project, {new}"},
        "restatement": {"dev": "I'm still busy {v}", "test": "the main project is still {v}"},
        "question": "What is the user's current project?",
    },
    "deadline": {
        "key_fact": {"dev": "my project is due on {v}", "test": "the deadline for my project is {v}"},
        "explicit_update": {"dev": "my deadline has moved from {old} to {new}", "test": "the due date changed from {old} to {new}"},
        "new_project": {"dev": "the new project is due on {new}", "test": "the new project's deadline is {new}"},
        "restatement": {"dev": "the deadline is still {v}", "test": "we're still aiming for {v}"},
        "question": "When is the user's current project due?",
    },
    "work_tool": {
        "key_fact": {"dev": "I do most of my work in {v}", "test": "{v} is the tool I use all day"},
        "explicit_update": {"dev": "I've switched from {old} to {new} for my work", "test": "I dropped {old} and now use {new}"},
        "restatement": {"dev": "I'm still doing everything in {v}", "test": "everything still lives in {v}"},
        "question": "Which tool does the user mainly work in?",
    },
    "exercise": {
        "key_fact": {"dev": "I run on {v}", "test": "my runs are on {v}"},
        "explicit_update": {"dev": "I switched my runs to {new} instead of {old}", "test": "I now run on {new}, not {old}"},
        "restatement": {"dev": "I'm still running on {v}", "test": "running is still on {v}"},
        "question": "When does the user go running?",
    },
    "class": {
        "key_fact": {"dev": "my {act} are on {v}", "test": "I have {act} on {v}"},
        "explicit_update": {"dev": "my {act} moved from {old} to {new}", "test": "my {act} are now on {new} instead of {old}"},
        "restatement": {"dev": "my {act} are still on {v}", "test": "I still have {act} on {v}"},
        "question": "When does the user have {act}?",
    },
    "pet": {
        "key_fact": {"dev": "I have {v}", "test": "I live with {v}"},
        "question": "What pet does the user have?",
    },
    "allergy": {
        "key_fact": {"dev": "I'm allergic to {v}", "test": "I have a {v} allergy"},
        "restatement": {"dev": "remember, no {v} for me", "test": "and still no {v}, of course"},
        "question": "Which food allergy does the user have?",
    },
    "diet": {"question": "What does the user eat?"},
    "answer_style": {"question": "The user asks a quick general question. How should the answer be formatted?"},
}

DISTRACTOR = {
    "pet": {"dev": "my {rel} just got {v}", "test": "my {rel} adopted {v}"},
    "allergy": {"dev": "my {rel} is allergic to {v}", "test": "my {rel} can't have {v}"},
    "residence": {"dev": "my {rel} just moved to {v}", "test": "my {rel} found a flat in {v}"},
    "employer": {"dev": "my {rel} started a job at {v}", "test": "my {rel} now works at {v}"},
    "diet": {"dev": "my {rel} has gone vegan", "test": "my {rel} stopped eating all animal products"},
}

TEMPORARY = {
    "trip": {"ev": {"dev": "I'll be in {city} {reason} until {until}", "test": "I'm away in {city} {reason} until {until}"}},
    "injury": {"ev": {"dev": "I sprained my ankle, so no running until {until}", "test": "my knee is sore, so the doctor said no running until {until}"}},
    "class_pause": {"ev": {"dev": "I'm pausing my {act} until {until}", "test": "my {act} are on a break until {until}"}},
}

# Noise: asides unrelated to the user's lasting profile. {m} is a unique invented marker word.
NOISE = {
    "dev": ["the cafe downstairs, {m}, repainted its sign again", "a bus went past with a huge {m} perfume advert",
            "the {m} tower across the street is covered in scaffolding", "someone left a {m} tote bag in the lift",
            "a {m} delivery van blocked the road for an hour", "the {m} billboard outside my window finally changed",
            "a street band called {m} was playing outside the station", "the {m} printer on our floor jammed twice",
            "I saw an old {m} cartoon on the flight screen", "the {m} kiosk near the pier was closed today"],
    "test": ["the {m} bakery by the tram stop had a queue around the block", "my neighbour's {m} wind chime kept me up",
             "a {m} poster fell off the wall in the lobby", "the {m} vending machine ate my coins again",
             "I walked past a shop called {m} that sells only umbrellas", "the {m} ferry was ten minutes late",
             "a pigeon sat on the {m} sign all morning", "the {m} lift in the mall is out of order",
             "there was a {m} balloon stuck in the tree outside", "the {m} newsstand switched to a new owner"],
}
_SYL = ["bra", "quo", "mir", "tes", "gran", "hol", "ard", "cin", "pel", "wex", "dun", "fal", "rook", "tam", "glen",
        "ox", "pim", "quil", "wren", "vel", "sor", "thal", "brin", "cor", "lun", "mar", "nol", "pry", "sel", "tor"]
_END = ["stead", "fold", "wick", "grove", "moor", "marsh", "mora", "hollow", "row", "mere", "vale", "lyn", "brask",
        "brel", "ane", "ton", "ley", "ith", "orn", "dell"]

TASKS = {
    "dev": ["write a short 'about me' paragraph for a portfolio website", "plan a week of simple meal-prep lunches",
            "draft interview questions for a small user study", "build a week-by-week timeline for a project",
            "make a packing list for a short trip", "turn rough meeting notes into a short summary",
            "write a status-update email to a stakeholder", "suggest three easy dinner recipes",
            "design a four-week 10k training plan", "practise useful phrases for ordering food abroad",
            "make a checklist for moving flats", "write a short reflection on the past month",
            "prepare an agenda for a one-hour team meeting", "brainstorm birthday gift ideas for a family member",
            "plan a relaxed weekend schedule", "draft a schedule for the holidays", "set up a simple monthly budget",
            "write notes for a sprint retrospective", "summarise the year and set three goals",
            "compare two laptops for everyday work", "plan a picnic for six people", "write a polite complaint email"],
    "test": ["outline a short presentation for colleagues", "plan a three-day city itinerary",
             "write a thank-you note to a mentor", "create a reading list for the next two months",
             "organise a cluttered weekly to-do list", "draft a cover letter opening paragraph",
             "plan a small dinner party menu", "make a study plan for an online course",
             "write a product review for a recent purchase", "set up a morning routine",
             "prepare questions for a doctor's appointment", "plan a home office desk setup",
             "summarise a long article into key points", "write a short speech for a friend's farewell",
             "plan a weekend hiking trip", "draft a feedback message for a teammate",
             "build a simple chore rota for a shared flat", "choose a houseplant for a dim room",
             "write an out-of-office reply", "plan a budget-friendly date night", "prepare a grocery list for the week",
             "outline a blog post about learning a new skill"],
}
