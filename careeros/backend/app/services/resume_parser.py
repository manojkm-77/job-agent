import io
import re
import json
from typing import List, Dict, Optional
from pypdf import PdfReader
from docx import Document


def extract_text_from_pdf(file_bytes: bytes) -> str:
    if not file_bytes:
        return ""
    reader = PdfReader(io.BytesIO(file_bytes))
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    return text.strip()


def extract_text_from_docx(file_bytes: bytes) -> str:
    doc = Document(io.BytesIO(file_bytes))
    text = "\n".join([paragraph.text for paragraph in doc.paragraphs if paragraph.text])
    return text.strip()


SKILLS_KEYWORDS = [
    "python", "java", "javascript", "typescript", "react", "node.js", "sql", "aws",
    "docker", "kubernetes", "git", "ci/cd", "agile", "scrum", "fastapi", "django",
    "flask", "postgresql", "mongodb", "redis", "linux", "bash", "html", "css",
    "tailwind", "graphql", "rest", "microservices", "machine learning", "data",
    "pandas", "numpy", "tensorflow", "pytorch", "c++", "c#", "go", "rust",
    "ruby", "php", "swift", "kotlin", "objective-c", "scala", "r", "matlab",
    "excel", "power bi", "tableau", "spark", "hadoop", "kafka", "elasticsearch",
    "terraform", "ansible", "jenkins", "github actions", "circleci", "figma",
    "photoshop", "illustrator", "blender", "unity", "unreal", "android", "ios",
    "flutter", "react native", "next.js", "vue", "angular", "svelte", "gatsby",
    "wordpress", "shopify", "salesforce", "sap", "oracle", "mysql", "mariadb",
    "sqlite", "cassandra", "couchbase", "neo4j", "rabbitmq", "activemq",
    "nginx", "apache", "tomcat", "iis", "azure", "gcp", "heroku", "vercel",
    "netlify", "cloudflare", "aws lambda", "serverless", "api gateway",
    "prometheus", "grafana", "datadog", "new relic", "splunk", "security",
    "penetration testing", "owasp", "ssl", "tls", "oauth", "jwt", "saml",
    "project management", "product management", "business analysis", "devops",
    "sre", "platform engineering", "site reliability", "cloud architecture",
    "solution architecture", "enterprise architecture", "data engineering",
    "data science", "data analytics", "business intelligence", "etl", "elt",
    "data warehouse", "data lake", "data mesh", "data governance", "data quality",
    "data visualization", "reporting", "dashboards", "kpis", "okrs", "strategy",
    "consulting", "stakeholder management", "client management", "vendor management"
]


def extract_skills(text: str) -> List[str]:
    text_lower = text.lower()
    found = []
    for skill in SKILLS_KEYWORDS:
        if skill in text_lower and skill not in found:
            found.append(skill)
    return sorted(found)


def extract_experience(text: str) -> List[Dict]:
    experiences = []
    lines = text.splitlines()
    current = {}
    in_exp = False
    exp_headers = re.compile(r"(experience|work history|professional experience|employment|career)", re.IGNORECASE)
    edu_headers = re.compile(r"(education|academic|qualifications|degree)", re.IGNORECASE)
    proj_headers = re.compile(r"(projects|portfolio|key projects)", re.IGNORECASE)
    cert_headers = re.compile(r"(certifications|certificates|credentials|licenses)", re.IGNORECASE)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current and in_exp:
                experiences.append(current)
                current = {}
                in_exp = False
            continue
        if exp_headers.search(stripped) and not edu_headers.search(stripped) and not proj_headers.search(stripped) and not cert_headers.search(stripped):
            in_exp = True
            continue
        if edu_headers.search(stripped) or proj_headers.search(stripped) or cert_headers.search(stripped):
            if current and in_exp:
                experiences.append(current)
                current = {}
            in_exp = False
            continue
        if in_exp:
            has_year = re.search(r"\b(20\d{2}|19\d{2})\b", stripped)
            has_role = re.search(r"(engineer|developer|manager|director|analyst|designer|consultant|specialist|lead|architect|coordinator|assistant|intern|trainee|executive|officer|administrator|technician|supervisor|recruiter|hr|marketing|sales|finance|accountant|auditor|lawyer|attorney|doctor|nurse|teacher|professor|researcher|scientist|advisor|strategist|planner)", stripped, re.IGNORECASE)
            if has_year and has_role:
                current.setdefault("periods", []).append(stripped)
                current.setdefault("roles", []).append(stripped)
            elif has_year:
                current.setdefault("periods", []).append(stripped)
            elif has_role:
                current.setdefault("roles", []).append(stripped)
            else:
                current.setdefault("descriptions", []).append(stripped)
    if current and in_exp:
        experiences.append(current)
    return experiences


def extract_education(text: str) -> List[Dict]:
    education = []
    lines = text.splitlines()
    current = {}
    in_edu = False
    edu_headers = re.compile(r"(education|academic|qualifications|degree)", re.IGNORECASE)
    exp_headers = re.compile(r"(experience|work history|professional experience|employment|career)", re.IGNORECASE)
    proj_headers = re.compile(r"(projects|portfolio|key projects)", re.IGNORECASE)
    cert_headers = re.compile(r"(certifications|certificates|credentials|licenses)", re.IGNORECASE)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current and in_edu:
                education.append(current)
                current = {}
                in_edu = False
            continue
        if edu_headers.search(stripped) and not exp_headers.search(stripped) and not proj_headers.search(stripped) and not cert_headers.search(stripped):
            in_edu = True
            continue
        if exp_headers.search(stripped) or proj_headers.search(stripped) or cert_headers.search(stripped):
            if current and in_edu:
                education.append(current)
                current = {}
            in_edu = False
            continue
        if in_edu:
            if re.search(r"\b(bachelor|master|ph\.?d|doctorate|mba|b\.?sc|m\.?sc|b\.?tech|m\.?tech|b\.?e|m\.?e|diploma|certificate|degree|university|college|school|institute)\b", stripped, re.IGNORECASE):
                current["institution"] = stripped
            elif re.search(r"\b(computer science|engineering|business|mathematics|physics|chemistry|biology|economics|finance|marketing|management|arts|science|humanities|social|law|medicine|nursing|education|psychology|sociology|history|literature|philosophy|music|design|media|journalism|communication|architecture|civil|mechanical|electrical|electronics|chemical|aerospace|environmental|biotechnology|genomics|neuroscience|astronomy|geology|statistics|actuarial|operations|supply chain|logistics|international|public relations|hospitality|tourism|agriculture|veterinary|pharmacy|dentistry|optometry|podiatry|osteopathy|midwifery|social work|counseling|therapy|audiology|speech|occupational|physical|rehabilitation|nutrition|dietetics|public health|epidemiology|biostatistics|health informatics|clinical|medical|surgical|radiology|pathology|microbiology|immunology|pharmacology|toxicology|botany|zoology|ecology|marine biology|conservation|forestry|horticulture|agronomy|animal science|food science|nutritional sciences|exercise science|kinesiology|sports science|athletic training|recreation|parks|leisure studies|urban planning|regional planning|landscape architecture|interior design|industrial design|graphic design|fine arts|performing arts|film|television|radio|game design|animation|visual effects|creative writing|technical writing|rhetoric|composition|linguistics|foreign languages|esl|applied linguistics|cultural studies|gender studies|african american studies|latin american studies|asian american studies|native american studies|middle eastern studies|european studies|pacific islander studies|jewish studies|islamic studies|religious studies|theology|divinity|pastoral counseling|church music|sacred music)\b", stripped, re.IGNORECASE):
                current.setdefault("fields", []).append(stripped)
            else:
                current.setdefault("notes", []).append(stripped)
    if current and in_edu:
        education.append(current)
    return education


def extract_projects(text: str) -> List[Dict]:
    projects = []
    lines = text.splitlines()
    current = {}
    in_proj = False
    proj_headers = re.compile(r"(projects|portfolio|key projects|personal projects|side projects)", re.IGNORECASE)
    exp_headers = re.compile(r"(experience|work history|professional experience|employment|career)", re.IGNORECASE)
    edu_headers = re.compile(r"(education|academic|qualifications|degree)", re.IGNORECASE)
    cert_headers = re.compile(r"(certifications|certificates|credentials|licenses)", re.IGNORECASE)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current and in_proj:
                projects.append(current)
                current = {}
                in_proj = False
            continue
        if proj_headers.search(stripped) and not exp_headers.search(stripped) and not edu_headers.search(stripped) and not cert_headers.search(stripped):
            in_proj = True
            continue
        if exp_headers.search(stripped) or edu_headers.search(stripped) or cert_headers.search(stripped):
            if current and in_proj:
                projects.append(current)
                current = {}
            in_proj = False
            continue
        if in_proj:
            if re.search(r"(https?://|github\.com|gitlab\.com|bitbucket\.org)", stripped):
                current["url"] = stripped
            else:
                current.setdefault("descriptions", []).append(stripped)
    if current and in_proj:
        projects.append(current)
    return projects


def extract_certifications(text: str) -> List[str]:
    certs = []
    lines = text.splitlines()
    in_cert = False
    cert_headers = re.compile(r"(certifications|certificates|credentials|licenses)", re.IGNORECASE)
    exp_headers = re.compile(r"(experience|work history|professional experience|employment|career)", re.IGNORECASE)
    edu_headers = re.compile(r"(education|academic|qualifications|degree)", re.IGNORECASE)
    proj_headers = re.compile(r"(projects|portfolio|key projects)", re.IGNORECASE)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if cert_headers.search(stripped) and not exp_headers.search(stripped) and not edu_headers.search(stripped) and not proj_headers.search(stripped):
            in_cert = True
            continue
        if exp_headers.search(stripped) or edu_headers.search(stripped) or proj_headers.search(stripped):
            in_cert = False
            continue
        if in_cert and stripped:
            if re.search(r"(certified|certificate|certification|license|accreditation|credential)", stripped, re.IGNORECASE) or re.search(r"\b(aws|azure|gcp|google|microsoft|oracle|cisco|comptia|pmp|cpa|cfa|scrum|agile|itil|six sigma|lean|kaizen|pmbok|prince2|toefl|ielts|gre|gmat|sat|act|dat|oat|mcat|lsat|bar exam|civil service|notary|real estate|insurance|securities|series|cfa|cfp|cma|cia|cisa|cism|crisc|ceh|oscp|osce|cnd|casp|cysa+|pentest+|gsec|gcih|gmon|gcwn|gcss|gceh|gxpn|gdva|gspn|gnet|gsec|gcfe|g479|gspn|gisp|gctl|gcti|gcda|gcda|gced|gceh|gcfa|gcfr|gcic|gcih|gcia|gcwn|gcux|gcva|gspn|gisp|gctl|gcti|gcda|gced|gceh|gcfa|gcfr|gcic|gcih|gcia|gcwn|gcux|gcva)\b", stripped, re.IGNORECASE):
                certs.append(stripped)
    return certs


def parse_resume(file_bytes: bytes, file_type: str) -> Dict:
    if file_type == "pdf":
        text = extract_text_from_pdf(file_bytes)
    elif file_type in ("docx", "doc"):
        text = extract_text_from_docx(file_bytes)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

    if not text:
        return {"content": "", "skills": [], "experience": [], "projects": [], "education": [], "certifications": []}

    return {
        "content": text,
        "skills": extract_skills(text),
        "experience": extract_experience(text),
        "projects": extract_projects(text),
        "education": extract_education(text),
        "certifications": extract_certifications(text),
    }
