import re
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from collections import Counter

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "he",
    "in", "is", "it", "its", "of", "on", "that", "the", "to", "was", "were",
    "will", "with", "the", "this", "but", "they", "have", "had", "what", "when",
    "where", "who", "which", "why", "how", "all", "each", "every", "both", "few",
    "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own",
    "same", "so", "than", "too", "very", "can", "will", "just", "should", "now",
    "also", "into", "over", "after", "under", "through", "during", "before",
    "between", "within", "without", "again", "further", "then", "once", "here",
    "there", "where", "why", "because", "until", "while", "although", "though",
    "whether", "while", "since", "unless", "except", "upon", "about", "against",
    "among", "around", "along", "across", "behind", "beyond", "despite", "down",
    "inside", "outside", "toward", "towards", "upon", "via", "whether", "yet",
    "you", "your", "we", "our", "us", "i", "me", "my", "mine", "he", "him",
    "his", "she", "her", "hers", "it", "its", "they", "them", "their", "theirs",
    "us", "our", "ours", "able", "across", "after", "afterwards", "against",
    "almost", "alone", "already", "among", "amongst", "another", "anyhow", "anyone",
    "anything", "anywhere", "become", "becomes", "becoming", "been", "beforehand",
    "behind", "being", "beside", "besides", "besides", "beyond", "certain",
    "certainly", "clearly", "could", "done", "due", "during", "each", "either",
    "else", "elsewhere", "enough", "etc", "everyone", "everything", "everywhere",
    "except", "farther", "followed", "following", "found", "get", "gets", "getting",
    "give", "given", "gives", "go", "goes", "gone", "got", "gotten", "happens",
    "hardly", "hence", "hereafter", "hereby", "herein", "hereupon", "however",
    "indeed", "instead", "keep", "keeps", "kept", "know", "known", "knows",
    "last", "lately", "later", "latter", "least", "less", "let", "lets", "likely",
    "little", "look", "looking", "looks", "made", "many", "may", "maybe", "mean",
    "meanwhile", "might", "moreover", "mostly", "much", "must", "name", "namely",
    "necessary", "need", "needs", "neither", "never", "nevertheless", "next",
    "nobody", "none", "nothing", "nowhere", "often", "once", "one", "ones",
    "only", "onto", "others", "ought", "ourselves", "out", "perhaps", "please",
    "possible", "probably", "provide", "provides", "rather", "really", "regarding",
    "rather", "said", "same", "say", "says", "see", "seem", "seemed", "seeming",
    "seems", "several", "shall", "show", "showed", "shown", "shows", "somehow",
    "someone", "something", "sometime", "sometimes", "somewhat", "somewhere",
    "still", "such", "suppose", "take", "taken", "tell", "tends", "than", "that",
    "themselves", "then", "thence", "thereafter", "thereby", "therefore",
    "therein", "thereupon", "these", "they", "thing", "things", "think", "thinks",
    "third", "those", "though", "thought", "three", "throughout", "thru", "thus",
    "together", "took", "toward", "towards", "tried", "tries", "try", "trying",
    "twice", "two", "unless", "unlike", "until", "upon", "used", "using",
    "various", "via", "want", "wants", "was", "way", "ways", "we", "went",
    "were", "whatever", "whence", "whenever", "whereafter", "whereas", "whereby",
    "wherein", "whereupon", "wherever", "whether", "whichever", "while", "whilst",
    "whither", "whoever", "whom", "whose", "why", "whatever", "whenever",
    "wherever", "whichever", "within", "without", "would", "would", "yet", "you",
    "your", "yours", "yourself", "yourselves", "described", "described",
    "including", "include", "includes", "working", "work", "working", "role",
    "responsibilities", "responsibility", "requirements", "requirement", "skills",
    "skill", "experience", "years", "year", "preferred", "plus", "strong",
    "knowledge", "understanding", "familiarity", "ability", "capabilities",
    "capable", "using", "use", "used", "using", "well", "good", "great",
    "excellent", "proficient", "proficiency", "advanced", "intermediate",
    "basic", "fundamental", "deep", "solid", "hands", "on", "onsite", "remote",
    "hybrid", "based", "location", "locations", "join", "looking", "seeking",
    "applicant", "application", "apply", "candidate", "candidates", "team",
    "teams", "company", "business", "industry", "sector", "field", "domain",
    "area", "position", "opportunity", "opportunities", "job", "jobs", "title",
    "please", "submit", "resume", "cv", "cover", "letter", "email", "contact",
    "phone", "address", "apply", "application", "www", "http", "https", "com",
    "org", "net", "edu", "gov", "new", "open", "closed", "started", "ended",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december", "jan", "feb", "mar", "apr",
    "jun", "jul", "aug", "sep", "oct", "nov", "dec"
}


def _normalize(text: str) -> str:
    return text.lower().strip()


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9+#.]+", _normalize(text))


def _remove_stopwords(tokens: List[str]) -> List[str]:
    return [t for t in tokens if t not in STOP_WORDS and len(t) > 1]


def extract_keywords(text: str, top_n: int = 30) -> List[str]:
    tokens = _tokenize(text)
    clean = _remove_stopwords(tokens)
    counts = Counter(clean)
    return [word for word, _ in counts.most_common(top_n)]


def compute_keyword_match(resume_text: str, job_text: str) -> float:
    if not job_text or not resume_text:
        return 0.0
    job_keywords = set(extract_keywords(job_text, top_n=40))
    if not job_keywords:
        return 0.0
    resume_tokens = set(_tokenize(resume_text))
    matched = sum(1 for kw in job_keywords if kw in resume_tokens)
    return round(matched / len(job_keywords), 4)


def compute_skill_match(resume_skills: Optional[List[str]], job_text: str) -> float:
    if not resume_skills and not job_text:
        return 1.0
    if not resume_skills or not job_text:
        return 0.0
    job_keywords = set(_remove_stopwords(_tokenize(job_text)))
    resume_skill_set = {_normalize(s) for s in resume_skills}
    job_skill_set = {kw for kw in job_keywords if len(kw) > 2}
    if not job_skill_set:
        return 1.0
    matched = sum(1 for s in resume_skill_set if s in job_skill_set)
    return round(matched / len(job_skill_set), 4)


def _extract_years(text: str) -> float:
    pattern = re.compile(r"(\d+)\+?\s*(?:years?|yrs?|y\.?o\.?|year)", re.IGNORECASE)
    matches = pattern.findall(text)
    if matches:
        return max(float(m) for m in matches)
    range_pattern = re.compile(r"(\d{4})\s*[-–to]+\s*(?:present|current|(\d{4}))", re.IGNORECASE)
    range_matches = range_pattern.findall(text)
    if range_matches:
        current_year = datetime.now().year
        durations = []
        for start, end in range_matches:
            start_year = int(start)
            end_year = int(end) if end else current_year
            durations.append(end_year - start_year)
        return max(durations)
    return 0.0


def _get_degree_level(edu_list: Optional[List[Dict]]) -> int:
    if not edu_list:
        return 0
    levels = {
        "phd": 5, "doctorate": 5, "doctor": 5,
        "master": 4, "masters": 4, "mba": 4, "m.sc": 4, "m.tech": 4, "m.e": 4,
        "bachelor": 3, "bachelors": 3, "b.sc": 3, "b.tech": 3, "b.e": 3, "bs": 3, "ba": 3,
        "associate": 2, "diploma": 2, "certificate": 1, "high school": 1, "secondary": 1,
    }
    max_level = 0
    for edu in edu_list:
        text = " ".join(str(v) for v in edu.values()).lower()
        for key, val in levels.items():
            if key in text:
                max_level = max(max_level, val)
    return max_level


def compute_experience_match(resume_experience: Optional[List[Dict]], job_text: str) -> float:
    if not job_text:
        return 1.0
    required_years = _extract_years(job_text)
    resume_years = 0.0
    if resume_experience:
        periods = []
        for exp in resume_experience:
            if "periods" in exp:
                periods.extend(exp["periods"])
            elif "period" in exp:
                periods.append(str(exp["period"]))
        for period in periods:
            years = _extract_years(period)
            if years > 0:
                resume_years = max(resume_years, years)
    if required_years <= 0:
        return 0.8
    if resume_years >= required_years:
        return 1.0
    ratio = resume_years / required_years
    return round(max(0.0, ratio), 4)


def compute_education_match(resume_education: Optional[List[Dict]], job_text: str) -> float:
    if not job_text:
        return 1.0
    required_level = 0
    levels = {
        "phd": 5, "doctorate": 5, "doctor": 5,
        "master": 4, "masters": 4, "mba": 4, "m.sc": 4, "m.tech": 4, "m.e": 4,
        "bachelor": 3, "bachelors": 3, "b.sc": 3, "b.tech": 3, "b.e": 3, "bs": 3, "ba": 3,
        "associate": 2, "diploma": 2, "certificate": 1, "high school": 1, "secondary": 1,
    }
    job_lower = _normalize(job_text)
    for key, val in levels.items():
        if key in job_lower:
            required_level = max(required_level, val)
    if required_level <= 0:
        return 0.8
    candidate_level = _get_degree_level(resume_education)
    if candidate_level >= required_level:
        return 1.0
    return round(candidate_level / required_level, 4)


def compute_overall_match(keyword: float, skill: float, experience: float, education: float) -> float:
    weights = {
        "keyword": 0.25,
        "skill": 0.35,
        "experience": 0.25,
        "education": 0.15,
    }
    score = (
        keyword * weights["keyword"]
        + skill * weights["skill"]
        + experience * weights["experience"]
        + education * weights["education"]
    )
    return round(score, 4)


def generate_missing_skills(resume_skills: Optional[List[str]], job_text: str) -> List[str]:
    if not resume_skills or not job_text:
        return []
    resume_skill_set = {_normalize(s) for s in resume_skills}
    job_keywords = set(_remove_stopwords(_tokenize(job_text)))
    job_skill_set = {kw for kw in job_keywords if len(kw) > 2}
    missing = [s for s in job_skill_set if s not in resume_skill_set]
    return sorted(missing)


def generate_suggestions(
    keyword_match: float,
    skill_match: float,
    experience_match: float,
    education_match: float,
    missing_skills: List[str],
    job_title: str,
) -> List[str]:
    suggestions = []
    if skill_match < 0.5:
        suggestions.append(f"Highlight more relevant technical skills for {job_title or 'this role'}.")
    if keyword_match < 0.3:
        suggestions.append("Incorporate more job description keywords into your resume content.")
    if experience_match < 0.5:
        suggestions.append("Add more quantifiable achievements and relevant project experience.")
    if education_match < 0.7:
        suggestions.append("Consider emphasizing relevant coursework, certifications, or degree programs.")
    if missing_skills:
        top_missing = missing_skills[:5]
        suggestions.append(f"Address gaps in: {', '.join(top_missing)}.")
    if not suggestions:
        suggestions.append("Resume aligns well with the job description. Minor tweaks may improve ranking.")
    return suggestions


def generate_reasons(
    keyword_match: float,
    skill_match: float,
    experience_match: float,
    education_match: float,
    overall: float,
) -> List[str]:
    reasons = []
    if overall >= 0.8:
        reasons.append("Strong overall alignment with the job requirements.")
    elif overall >= 0.6:
        reasons.append("Moderate fit with some gaps to address.")
    else:
        reasons.append("Low alignment with the job requirements.")
    if keyword_match >= 0.7:
        reasons.append("Resume contains most key job description terms.")
    elif keyword_match < 0.4:
        reasons.append("Resume lacks many keywords from the job description.")
    if skill_match >= 0.7:
        reasons.append("Most required skills are present in the resume.")
    elif skill_match < 0.4:
        reasons.append("Several required skills are missing from the resume.")
    if experience_match >= 0.8:
        reasons.append("Experience level meets or exceeds requirements.")
    elif experience_match < 0.5:
        reasons.append("Experience level falls significantly short of requirements.")
    if education_match >= 0.8:
        reasons.append("Education credentials meet requirements.")
    elif education_match < 0.6:
        reasons.append("Education credentials may not meet requirements.")
    return reasons


def evaluate_job(overall_score: float, threshold: float = 0.6) -> bool:
    return overall_score >= threshold


def rank_jobs(results: List[Dict]) -> List[Dict]:
    return sorted(results, key=lambda x: x.get("overall", 0), reverse=True)
