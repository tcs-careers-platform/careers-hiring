from datetime import UTC, datetime, timedelta


def date(delta=0):
    return (datetime.now(UTC) + timedelta(days=delta)).isoformat(timespec="seconds")


people = {
    "Candidate": (
        "Ananya Sharma",
        "Product designer",
        "Figma, Prototyping, User research, Design systems",
        "Bengaluru",
    ),
    "Recruiter": (
        "Rohan Mehta",
        "Talent acquisition partner",
        "Technology, Design",
        "Mumbai",
    ),
    "Manager": ("Maya George", "Hiring manager", "Product engineering", "Chennai"),
    "Interviewer": ("Vikram Rao", "Engineering lead", "Cloud, Architecture", "Pune"),
    "HR": ("Priya Patel", "People operations", "Onboarding", "Mumbai"),
    "Admin": ("Naveen Kumar", "Platform administrator", "Operations", "Hyderabad"),
    "Support": ("Ria Sen", "Candidate support", "Candidate experience", "Kolkata"),
}
cities = [
    "Bengaluru",
    "Hyderabad",
    "Pune",
    "Chennai",
    "Mumbai",
    "Delhi NCR",
    "Kolkata",
    "Kochi",
]
catalog = {
    "Engineering": (
        "Build reliable products used by enterprise teams across the world. Own features from technical design through deployment and partner with peers on code quality.",
        [
            ("Senior Software Engineer", "Java, Spring Boot, Microservices"),
            ("Full Stack Developer", "React, Node.js, TypeScript"),
            ("Python Developer", "Python, FastAPI, SQL"),
            ("Graduate Engineer Trainee", "Programming, OOP, SQL"),
            ("Android Developer", "Kotlin, Android, REST"),
            ("Frontend Engineer", "React, CSS, JavaScript"),
            ("Test Automation Engineer", "Selenium, Java, CI/CD"),
            ("Backend Developer", "Python, Django, PostgreSQL"),
        ],
    ),
    "Design": (
        "Turn complex business workflows into intuitive experiences. Collaborate with researchers, engineers and product leads, then validate your work with real users.",
        [
            ("UX Designer", "Figma, Prototyping, User research"),
            ("Product Designer", "Figma, Design systems, UX"),
            ("Design Intern", "Figma, Wireframing, UI"),
            ("UX Researcher", "User research, Analytics, Testing"),
        ],
    ),
    "Data & AI": (
        "Turn large datasets into decisions. Work with cross-functional teams to design experiments, communicate results and monitor data quality in production.",
        [
            ("Data Scientist", "Python, Machine learning, SQL"),
            ("Data Analyst", "SQL, Power BI, Excel"),
            ("AI Engineer", "Python, LLMs, PyTorch"),
            ("Data Engineer", "Spark, ETL, SQL"),
            ("Analytics Intern", "Python, Statistics, Excel"),
        ],
    ),
    "Cloud": (
        "Design resilient infrastructure and improve deployment speed. Work with delivery teams on observability, performance, cost and operational readiness.",
        [
            ("Cloud Solutions Architect", "AWS, Kubernetes, Terraform"),
            ("DevOps Engineer", "Azure, Docker, CI/CD"),
            ("Site Reliability Engineer", "Linux, Python, Kubernetes"),
            ("Cloud Support Associate", "Linux, Networks, AWS"),
        ],
    ),
    "Consulting": (
        "Help clients redesign business processes. Facilitate workshops, translate business goals into requirements and guide teams through delivery.",
        [
            ("Business Analyst", "Agile, SQL, Jira"),
            ("SAP Consultant", "SAP, HANA, ERP"),
            ("Product Manager", "Strategy, Analytics, Agile"),
            ("Process Associate", "Excel, Communication, Operations"),
        ],
    ),
    "Security": (
        "Help enterprise teams protect their systems. Review controls, investigate alerts and document clear remediation plans with infrastructure owners.",
        [
            ("Cybersecurity Analyst", "SIEM, Networks, Linux"),
            ("Identity Engineer", "IAM, SSO, Azure"),
            ("Security Consultant", "Risk, Compliance, Audit"),
        ],
    ),
}


def seed(add):
    for role, (name, title, skills, city) in people.items():
        add(
            "profile",
            role,
            dict(
                name=name,
                title=title,
                skills=skills,
                city=city,
                email=name.lower().replace(" ", ".") + "@example.invalid",
                years="4",
                bio="",
                availability="Mon–Fri, 10 AM–5 PM IST",
                alerts=True,
                pool=False,
                saved=[],
                searches=[],
            ),
        )
    add("settings", "config", dict(maintenance=False, ai=True, alerts=True, notice=""))
    templates = [(cat, *pair) for cat, (_, jobs) in catalog.items() for pair in jobs]
    modes = ["Hybrid", "On-site", "Remote", "Hybrid", "On-site"]
    for i in range(48):
        cat, title, skills = templates[
            (
                [
                    0,
                    8,
                    12,
                    17,
                    1,
                    21,
                    25,
                    9,
                    13,
                    18,
                    2,
                    22,
                    3,
                    10,
                    14,
                    19,
                    4,
                    23,
                    26,
                    11,
                    15,
                    20,
                    5,
                    24,
                    27,
                    16,
                    6,
                    7,
                ]
                + list(range(20))
            )[i]
        ]
        level = (
            0
            if any(k in title for k in ["Intern", "Trainee", "Associate"])
            else [4, 2, 3, 7, 3, 2, 1][i % 7]
        )
        add(
            "job",
            str(102451 + i),
            dict(
                title=title,
                category=cat,
                skills=skills,
                city=cities[i % 8],
                mode=modes[i % 5],
                years=level,
                maximum=level + ([4, 3, 3, 5][i % 4] if level else 1),
                description=catalog[cat][0],
                status="Open",
                seats=3,
                posted=date(-i / 6 - 0.08),
                deadline=date(20 + i % 10),
                owner="Recruiter",
                program="Internship"
                if "Intern" in title
                else "Graduate"
                if level == 0
                else "Professional",
                employment="Internship" if "Intern" in title else "Full-time",
            ),
        )
    for i, (name, stage) in enumerate(
        [
            ("Arjun Kapoor", "Review"),
            ("Meera Nair", "Assessment"),
            ("Aditya Shah", "Interview"),
            ("Sara Thomas", "Decision"),
            ("Neha Jain", "Offer draft"),
            ("Ishan Das", "Review"),
            ("Kiran Bose", "Review"),
        ]
    ):
        add(
            "application",
            "AP-20" + str(i),
            dict(
                job=str(102451 + i),
                candidate="demo" + str(i),
                profile=dict(
                    name=name,
                    email="demo" + str(i) + "@example.invalid",
                    city=cities[i],
                    years=str(i + 3),
                    skills=templates[i][2],
                    bio="I enjoy solving complex business problems in collaborative teams.",
                ),
                stage=stage,
                history=[dict(at=date(-2), stage=stage, note="Application received")],
                notes=[],
                messages=[],
                created=date(-2),
                owner="Recruiter",
                due=date(1),
                feedback="",
                answers="",
                slot=date(2) if stage == "Interview" else "",
            ),
        )
    for i, name in enumerate(
        [
            "Graduate hiring drive",
            "Business services drive",
            "Research internship drive",
        ]
    ):
        add(
            "drive",
            "D" + str(i + 1),
            dict(
                title=name,
                year=datetime.now().year,
                deadline=date(12 + i),
                capacity=150,
                registered=[],
                submitted=[],
                qualification=["BE / BTech", "BBA / BCom", "ME / MTech"][i],
                job=str([102463, 102474, 102476][i]),
            ),
        )
