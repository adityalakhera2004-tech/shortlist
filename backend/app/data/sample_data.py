"""
Demo content: job description templates and eight fictional candidates with a
deliberate spread of fit across the templates. The same resume data feeds the
on-the-fly sample PDFs served by the API and scripts/generate_sample_resumes.py.
All people, companies and contact details are invented.
"""

from __future__ import annotations

from functools import lru_cache

JOB_TEMPLATES = [
    {
        "id": "senior-react",
        "title": "Senior React Developer",
        "team": "Web Platform",
        "description": """Senior React Developer — Web Platform

About the role
We're rebuilding our customer dashboard as a fast, accessible single-page app used by 40,000 operations teams every day. You'll own large parts of the frontend architecture and help set the bar for quality across the web team.

What you'll do
- Build and ship complex product features in React and TypeScript, from technical design to production.
- Evolve our component library and design system together with product designers in Figma.
- Improve web performance and Core Web Vitals across key flows; profile and fix rendering bottlenecks.
- Integrate with GraphQL and REST APIs and design client-side data caching with React Query.
- Write reliable automated tests with Jest, React Testing Library and Playwright.
- Mentor engineers through code review and pairing, and communicate trade-offs clearly to product partners.

Requirements
- 5+ years of professional frontend experience, including 3+ years building production apps with React.
- Expert knowledge of TypeScript, modern JavaScript, HTML and CSS.
- Strong grasp of accessibility (WCAG) and responsive design.
- Experience with Next.js or another server-side rendering framework.
- Comfortable with Git, CI/CD pipelines and code review workflows.

Nice to have
- Experience with Tailwind CSS and Storybook.
- Familiarity with Node.js for building backend-for-frontend services.
- Experience with micro-frontends or monorepo tooling is a plus.
""",
    },
    {
        "id": "data-scientist",
        "title": "Data Scientist",
        "team": "Growth Analytics",
        "description": """Data Scientist — Growth Analytics

About the team
Growth Analytics answers the questions that shape our pricing, onboarding and retention strategy. We partner closely with product managers and engineers and care about decisions, not dashboards.

What you'll do
- Design, run and analyse A/B tests and other experiments; recommend ship or no-ship decisions.
- Build machine learning models for churn prediction, lead scoring and demand forecasting.
- Develop features and data pipelines with SQL and Python on top of Snowflake and dbt.
- Apply statistics and causal inference to measure the impact of product launches.
- Present findings to stakeholders and turn ambiguous business questions into analysis plans.

Requirements
- 3+ years of experience in data science or quantitative analytics.
- Strong Python skills including pandas, NumPy and scikit-learn.
- Advanced SQL and experience with large analytical warehouses.
- Solid foundation in statistics, hypothesis testing and experiment design.
- Excellent communication skills and experience working with non-technical stakeholders.

Preferred
- Experience with XGBoost or other gradient boosting libraries.
- Experience with Airflow and data visualization tools such as Tableau or Looker.
- Exposure to deep learning with PyTorch.
""",
    },
    {
        "id": "backend-python",
        "title": "Backend Engineer (Python)",
        "team": "Core Services",
        "description": """Backend Engineer (Python) — Core Services

About the role
Core Services runs the APIs behind billing, identity and notifications, handling 20k requests per second at peak. You'll design new services and make the existing ones faster and more reliable.

What you'll do
- Design and build REST APIs and internal services in Python with FastAPI.
- Model data in PostgreSQL and tune slow queries; use Redis for caching and rate limiting.
- Build event-driven workflows with Kafka and background jobs with Celery.
- Containerize services with Docker and deploy them to Kubernetes on AWS.
- Own services end-to-end in production, including on-call and incident response.

Requirements
- 4+ years of backend engineering experience with Python.
- Production experience with FastAPI, Django or Flask.
- Strong PostgreSQL and SQL skills, including schema design and query optimization.
- Experience with asynchronous programming (asyncio) and API design.
- Solid testing habits with pytest and continuous integration.
- Clear written communication and a collaborative approach to system design.

Nice to have
- Experience with gRPC or GraphQL.
- Familiarity with Terraform and observability tooling such as Prometheus or Datadog.
""",
    },
    {
        "id": "platform-engineer",
        "title": "Platform Engineer",
        "team": "Infrastructure",
        "description": """Platform Engineer — Infrastructure

About the team
Infrastructure builds the paved road every engineer at the company uses to ship: clusters, pipelines, observability and the tooling around them.

What you'll do
- Operate and scale multi-region Kubernetes clusters on AWS and GCP.
- Manage all infrastructure as code with Terraform and Helm.
- Build fast, reliable CI/CD pipelines with GitHub Actions.
- Run the observability stack (Prometheus, Grafana, OpenTelemetry) and define SLOs with service teams.
- Lead incident response and blameless postmortems; drive reliability improvements.

Requirements
- 4+ years in SRE, DevOps or platform engineering roles.
- Deep hands-on experience with Kubernetes, Docker and Linux.
- Strong Terraform skills and experience managing AWS at scale.
- Proficiency in Go or Python for tooling and automation.
- Experience with monitoring and alerting, on-call rotations and incident management.

Nice to have
- Experience with service meshes, Ansible or serverless platforms.
- Certifications such as CKA or AWS Solutions Architect.
""",
    },
]

SAMPLE_RESUMES = [
    {
        "id": "maya-chen",
        "name": "Maya Chen",
        "headline": "Senior Frontend Engineer",
        "contact": [
            "maya.chen@mailbox.dev",
            "+1 (415) 555-0142",
            "San Francisco, CA",
            "linkedin.com/in/mayachen-dev",
            "github.com/mayachen",
        ],
        "summary": "Senior frontend engineer with 7 years of experience building accessible, high-performance React and TypeScript applications. I lead design system work, mentor engineers, and care about fast, inclusive interfaces.",
        "experience": [
            {
                "title": "Senior Frontend Engineer, Lumen Analytics",
                "period": "Mar 2021 – Present",
                "bullets": [
                    "Led the rebuild of the analytics dashboard in React 18, TypeScript and Next.js, cutting largest contentful paint by 42%.",
                    "Created and maintain a component library and design system in Storybook used by 6 product teams, built with Figma designers.",
                    "Introduced React Query for server-state caching on top of our GraphQL API, removing 9k lines of Redux boilerplate.",
                    "Drove WCAG 2.1 AA accessibility compliance across 120 screens; added automated a11y checks to CI/CD.",
                    "Mentored 4 engineers and ran weekly code review sessions; partnered with product managers on technical trade-offs.",
                ],
            },
            {
                "title": "Frontend Engineer, Parcelly",
                "period": "Jun 2018 – Feb 2021",
                "bullets": [
                    "Built the merchant onboarding flow in React and Redux with responsive design for mobile and desktop.",
                    "Wrote unit and integration tests with Jest and React Testing Library, raising coverage from 35% to 80%.",
                    "Added Playwright end-to-end tests for checkout and reduced production regressions by half.",
                    "Collaborated with backend engineers on REST API contracts and a Node.js backend-for-frontend layer.",
                ],
            },
        ],
        "skills": "React, TypeScript, JavaScript, Next.js, HTML, CSS, Tailwind CSS, GraphQL, React Query, Redux, Jest, Playwright, Storybook, Node.js, Git, Web Vitals, Accessibility",
        "education": ["B.S. Computer Science, University of Washington, 2018"],
    },
    {
        "id": "daniel-okafor",
        "name": "Daniel Okafor",
        "headline": "Full-Stack Engineer",
        "contact": [
            "daniel.okafor@inbox.io",
            "+44 20 7946 0321",
            "London, UK",
            "linkedin.com/in/danielokafor",
            "github.com/dokafor",
        ],
        "summary": "Full-stack engineer with 5 years of experience shipping web products end to end with Node.js, Express, React and PostgreSQL on AWS.",
        "experience": [
            {
                "title": "Full-Stack Engineer, Tidewater Labs",
                "period": "Jan 2022 – Present",
                "bullets": [
                    "Built REST APIs with Node.js and Express serving 3M requests per day, backed by PostgreSQL and Redis.",
                    "Developed customer-facing React features with JavaScript and CSS modules; migrated parts to TypeScript.",
                    "Containerized services with Docker and deployed them to AWS ECS with GitHub Actions CI/CD pipelines.",
                    "Worked in a cross-functional agile team and owned the billing service end to end.",
                ],
            },
            {
                "title": "Software Developer, Brightside Media",
                "period": "Aug 2019 – Dec 2021",
                "bullets": [
                    "Maintained an Angular admin panel and a MongoDB-backed content API.",
                    "Wrote Jest unit tests and improved build times by moving from Webpack 4 to Vite.",
                ],
            },
        ],
        "skills": "JavaScript, TypeScript, Node.js, Express, React, Angular, PostgreSQL, MongoDB, Redis, Docker, AWS, GitHub Actions, Jest",
        "education": ["B.Eng. Software Engineering, University of Leeds, 2019"],
    },
    {
        "id": "priya-raman",
        "name": "Priya Raman",
        "headline": "Data Scientist",
        "contact": [
            "priya.raman@quantmail.com",
            "+91 98450 12345",
            "Bengaluru, India",
            "linkedin.com/in/priyaraman-ds",
            "github.com/praman",
        ],
        "summary": "Data scientist with 6 years of experience in experimentation, causal inference and machine learning for consumer products. I translate messy business questions into clear analysis and decisions.",
        "experience": [
            {
                "title": "Senior Data Scientist, Cartwheel Commerce",
                "period": "Apr 2021 – Present",
                "bullets": [
                    "Designed and analysed 60+ A/B tests on pricing and onboarding; built an experimentation guide adopted company-wide.",
                    "Built a churn prediction model with XGBoost and scikit-learn that lifted retention campaign ROI by 18%.",
                    "Used difference-in-differences and causal inference to measure the impact of a loyalty program launch.",
                    "Developed feature pipelines in SQL and dbt on Snowflake, orchestrated with Airflow.",
                    "Presented findings to VP-level stakeholders and product managers in monthly business reviews.",
                ],
            },
            {
                "title": "Data Analyst, Northstar Insurance",
                "period": "Jul 2018 – Mar 2021",
                "bullets": [
                    "Built demand forecasting models for claims volume with time series methods in Python and pandas.",
                    "Created Tableau dashboards for operations leadership and automated weekly reporting.",
                    "Applied statistical analysis and hypothesis testing to evaluate process changes.",
                ],
            },
        ],
        "skills": "Python, pandas, NumPy, scikit-learn, XGBoost, SQL, Snowflake, dbt, Airflow, Statistics, A/B testing, Causal inference, Tableau, PyTorch (basic)",
        "education": [
            "M.S. Statistics, Indian Statistical Institute, 2018",
            "B.Sc. Mathematics, St. Xavier's College, 2016",
        ],
    },
    {
        "id": "lukas-brandt",
        "name": "Lukas Brandt",
        "headline": "Platform / Site Reliability Engineer",
        "contact": [
            "lukas.brandt@posteo.example",
            "+49 30 901820",
            "Berlin, Germany",
            "linkedin.com/in/lukasbrandt",
            "github.com/lbrandt",
        ],
        "summary": "Platform engineer with 8 years of experience running production infrastructure. Kubernetes, Terraform and observability are my daily tools; I care about boring, reliable systems.",
        "experience": [
            {
                "title": "Staff Platform Engineer, Ferrolabs",
                "period": "Feb 2020 – Present",
                "bullets": [
                    "Operate 14 Kubernetes clusters across AWS and GCP with Helm and Argo CD serving 300 microservices.",
                    "Manage all infrastructure as code with Terraform modules; cut environment provisioning from 2 days to 20 minutes.",
                    "Built the observability stack with Prometheus, Grafana and OpenTelemetry and defined SLOs with service teams.",
                    "Lead incident response and blameless postmortems; reduced pages per on-call week by 60%.",
                    "Wrote internal tooling in Go and Python for cluster upgrades and cost reporting.",
                ],
            },
            {
                "title": "DevOps Engineer, Kontor Systems",
                "period": "Sep 2016 – Jan 2020",
                "bullets": [
                    "Migrated Jenkins pipelines to GitHub Actions CI/CD for 40 repositories.",
                    "Containerized legacy services with Docker and automated Linux server configuration with Ansible.",
                ],
            },
        ],
        "skills": "Kubernetes, Docker, Terraform, Helm, AWS, GCP, Prometheus, Grafana, OpenTelemetry, GitHub Actions, Jenkins, Ansible, Linux, Go, Python, Bash",
        "education": ["B.Sc. Computer Science, TU Berlin, 2016", "Certified Kubernetes Administrator (CKA)"],
    },
    {
        "id": "sofia-alvarez",
        "name": "Sofia Alvarez",
        "headline": "Junior Frontend Developer",
        "contact": ["sofia.alvarez@fastmail.example", "+34 612 345 678", "Madrid, Spain", "github.com/sofiaalv"],
        "summary": "Frontend developer with 1.5 years of experience building responsive websites. Bootcamp graduate who loves turning Figma designs into clean, pixel-perfect pages.",
        "experience": [
            {
                "title": "Junior Frontend Developer, Pixelnest Agency",
                "period": "Jan 2024 – Present",
                "bullets": [
                    "Build marketing websites and landing pages with HTML, CSS and JavaScript from Figma designs.",
                    "Developed two small React apps for client campaigns using hooks and the Context API.",
                    "Improved Lighthouse scores on client sites by optimizing images and fonts.",
                    "Use Git and GitHub for version control and participate in team code review.",
                ],
            },
            {
                "title": "Frontend Bootcamp, Le Wagon",
                "period": "Jun 2023 – Dec 2023",
                "bullets": [
                    "Completed a 24-week full-time program covering JavaScript, React and responsive design.",
                ],
            },
        ],
        "skills": "HTML, CSS, JavaScript, React, Figma, Git, Responsive design",
        "education": [
            "Le Wagon Web Development Bootcamp, 2023",
            "B.A. Graphic Design, Universidad Complutense de Madrid, 2022",
        ],
    },
    {
        "id": "arjun-mehta",
        "name": "Arjun Mehta",
        "headline": "Backend Engineer",
        "contact": [
            "arjun.mehta@devmail.example",
            "+1 (646) 555-0177",
            "New York, NY",
            "linkedin.com/in/arjunmehta",
            "github.com/arjunm",
        ],
        "summary": "Backend engineer with 6 years of experience designing Python services and APIs that handle high-throughput workloads. Strong focus on PostgreSQL performance and reliable async systems.",
        "experience": [
            {
                "title": "Senior Backend Engineer, Ledgerline",
                "period": "May 2021 – Present",
                "bullets": [
                    "Designed payment and invoicing REST APIs in Python with FastAPI and asyncio handling 15k requests per second.",
                    "Optimized PostgreSQL schemas and queries with SQLAlchemy, cutting p95 latency from 480 ms to 90 ms.",
                    "Built event-driven pipelines with Kafka and background workers with Celery and Redis.",
                    "Deployed services with Docker to Kubernetes on AWS; participated in on-call and incident response.",
                    "Wrote pytest suites with 90% coverage and maintained continuous integration in GitHub Actions.",
                ],
            },
            {
                "title": "Software Engineer, Quillstack",
                "period": "Jul 2018 – Apr 2021",
                "bullets": [
                    "Built internal services with Django and Django REST Framework backed by PostgreSQL.",
                    "Added gRPC endpoints for service-to-service communication and wrote API design guidelines.",
                    "Collaborated with product and data teams on system design for a new reporting platform.",
                ],
            },
        ],
        "skills": "Python, FastAPI, Django, Flask, asyncio, PostgreSQL, SQLAlchemy, Redis, Kafka, Celery, Docker, Kubernetes, AWS, gRPC, pytest, Prometheus",
        "education": ["B.Tech Computer Science, IIT Bombay, 2018"],
    },
    {
        "id": "hannah-brooks",
        "name": "Hannah Brooks",
        "headline": "Senior Product Designer",
        "contact": [
            "hannah.brooks@studio.example",
            "+1 (503) 555-0110",
            "Portland, OR",
            "linkedin.com/in/hannahbrooks",
            "hannahbrooks.design",
        ],
        "summary": "Product designer with 7 years of experience designing B2B SaaS products. I run user research, build prototypes and maintain design systems with engineering partners.",
        "experience": [
            {
                "title": "Senior Product Designer, Fieldwork",
                "period": "Mar 2020 – Present",
                "bullets": [
                    "Led user research and usability testing for a scheduling product used by 2,000 field teams.",
                    "Built and maintain the Figma design system and documented accessibility guidelines for engineers.",
                    "Prototyped new onboarding flows that increased activation by 14%.",
                    "Partnered with frontend engineers to review implementation and component behaviour.",
                ],
            },
            {
                "title": "Product Designer, Orbit Health",
                "period": "Aug 2017 – Feb 2020",
                "bullets": [
                    "Designed patient-facing mobile and web experiences with a focus on accessibility.",
                    "Ran workshops with stakeholders to define product requirements.",
                ],
            },
        ],
        "skills": "Figma, User research, Prototyping, Design systems, Accessibility, Usability testing, HTML, CSS",
        "education": ["B.F.A. Interaction Design, California College of the Arts, 2017"],
    },
    {
        "id": "wei-zhang",
        "name": "Wei Zhang",
        "headline": "Machine Learning Engineer",
        "contact": [
            "wei.zhang@mlmail.example",
            "+65 8123 4567",
            "Singapore, Singapore",
            "linkedin.com/in/weizhang-ml",
            "github.com/wzhang",
        ],
        "summary": "Machine learning engineer with 5 years of experience taking models from notebook to production. Focus on deep learning, NLP and MLOps on Kubernetes.",
        "experience": [
            {
                "title": "Machine Learning Engineer, Sentiq",
                "period": "Oct 2021 – Present",
                "bullets": [
                    "Fine-tuned transformer models with PyTorch and Hugging Face for text classification across 12 languages.",
                    "Built model serving on Kubernetes with Docker and MLflow; reduced inference cost by 35%.",
                    "Created a feature store and Spark pipelines for training data used by 4 ML teams.",
                    "Ran offline evaluations and A/B tests with product analysts to validate model launches.",
                ],
            },
            {
                "title": "Data Engineer, Vantage Retail",
                "period": "Jan 2020 – Sep 2021",
                "bullets": [
                    "Built ETL pipelines in Python and SQL with Airflow on BigQuery.",
                    "Trained TensorFlow demand forecasting models for 800 stores.",
                ],
            },
        ],
        "skills": "Python, PyTorch, TensorFlow, Hugging Face, NLP, MLflow, Kubernetes, Docker, Spark, Airflow, SQL, BigQuery, scikit-learn, pandas",
        "education": ["M.Sc. Computer Science (Machine Learning), National University of Singapore, 2019"],
    },
]


def resume_to_text(resume: dict) -> str:
    """Plain-text rendering used for the TF-IDF background corpus."""
    parts = [
        resume["name"],
        resume["headline"],
        " | ".join(resume["contact"]),
        "Summary",
        resume["summary"],
        "Experience",
    ]
    for job in resume["experience"]:
        parts.append(f"{job['title']} {job['period']}")
        parts.extend(f"• {b}" for b in job["bullets"])
    parts += ["Skills", resume["skills"], "Education", *resume["education"]]
    return "\n".join(parts)


@lru_cache(maxsize=1)
def background_corpus() -> list[str]:
    return [t["description"] for t in JOB_TEMPLATES] + [resume_to_text(r) for r in SAMPLE_RESUMES]


def get_resume(resume_id: str) -> dict | None:
    return next((r for r in SAMPLE_RESUMES if r["id"] == resume_id), None)


# Graded relevance labels for evaluation (scripts/benchmark.py, model tests).
# 2 = the candidate the role was written for, 1 = plausible adjacent fit,
# 0 (omitted) = unrelated. Written by hand alongside the sample resumes, so
# they measure whether rankings are sensible, not real-world accuracy.
EVAL_RELEVANCE: dict[str, dict[str, int]] = {
    "senior-react": {"maya-chen": 2, "sofia-alvarez": 1, "daniel-okafor": 1},
    "data-scientist": {"priya-raman": 2, "wei-zhang": 1},
    "backend-python": {"arjun-mehta": 2, "daniel-okafor": 1},
    "platform-engineer": {"lukas-brandt": 2, "arjun-mehta": 1},
}

# Requirement / resume-line pairs that share no content words, plus an
# unrelated line. Probes whether an engine matches meaning or only vocabulary.
PARAPHRASE_PROBES: list[tuple[str, str, str]] = [
    (
        "Experience running container orchestration platforms in production.",
        "Operated Kubernetes clusters serving 300 microservices.",
        "Designed onboarding flows that increased activation by 14%.",
    ),
    (
        "Build automated pipelines for continuous integration and delivery.",
        "Migrated Jenkins jobs to GitHub Actions for 40 repositories.",
        "Presented quarterly findings to the leadership team.",
    ),
    (
        "Design and analyse controlled experiments to guide product decisions.",
        "Ran 60+ A/B tests on pricing and onboarding funnels.",
        "Wrote unit tests with Jest and React Testing Library.",
    ),
    (
        "Mentor junior engineers and grow the team's skills.",
        "Coached four developers through weekly pairing sessions.",
        "Tuned PostgreSQL queries, cutting p95 latency to 90 ms.",
    ),
    (
        "Predict which customers are likely to cancel their subscription.",
        "Built a churn model with XGBoost that lifted retention ROI by 18%.",
        "Containerized legacy services with Docker.",
    ),
    (
        "Make web pages usable for people relying on screen readers.",
        "Drove WCAG 2.1 AA compliance across 120 screens.",
        "Built ETL pipelines in Python with Airflow on BigQuery.",
    ),
]
