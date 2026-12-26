"""
Skill taxonomy used for keyword matching.

Each entry: (display name, category, kind, aliases)
  - kind is "hard" or "soft"
  - aliases are lowercase surface forms matched with word boundaries against
    normalized text. A trailing plural "s"/"es" is tolerated automatically.

CASE_SENSITIVE_PATTERNS holds regexes run against the *original* text for skills
whose lowercase form is an ordinary English word (Go, R, Express, Node).
"""

SKILLS: list[tuple[str, str, str, list[str]]] = [
    # ── Languages ────────────────────────────────────────────────────────────
    ("Python", "Languages", "hard", ["python", "python3"]),
    ("JavaScript", "Languages", "hard", ["javascript", "es6", "ecmascript"]),
    ("TypeScript", "Languages", "hard", ["typescript"]),
    ("Java", "Languages", "hard", ["java"]),
    ("Go", "Languages", "hard", ["golang"]),
    ("Rust", "Languages", "hard", ["rust"]),
    ("C++", "Languages", "hard", ["c++", "cpp"]),
    ("C#", "Languages", "hard", ["c#", ".net", "dotnet"]),
    ("Ruby", "Languages", "hard", ["ruby", "ruby on rails", "rails"]),
    ("PHP", "Languages", "hard", ["php", "laravel"]),
    ("Kotlin", "Languages", "hard", ["kotlin"]),
    ("Swift", "Languages", "hard", ["swift", "swiftui"]),
    ("Scala", "Languages", "hard", ["scala"]),
    ("R", "Languages", "hard", ["rstudio", "tidyverse"]),
    ("SQL", "Languages", "hard", ["sql", "t-sql", "pl/sql"]),
    ("Bash", "Languages", "hard", ["bash", "shell scripting", "shell script"]),
    ("HTML", "Languages", "hard", ["html", "html5", "semantic html"]),
    ("CSS", "Languages", "hard", ["css", "css3", "scss", "sass"]),
    # ── Frontend ─────────────────────────────────────────────────────────────
    ("React", "Frontend", "hard", ["react", "react.js", "reactjs", "react 18", "react hooks"]),
    ("Next.js", "Frontend", "hard", ["next.js", "nextjs", "next 14", "app router"]),
    ("Redux", "Frontend", "hard", ["redux", "redux toolkit", "zustand"]),
    ("Vue", "Frontend", "hard", ["vue", "vue.js", "vuejs", "nuxt"]),
    ("Angular", "Frontend", "hard", ["angular", "angularjs"]),
    ("Svelte", "Frontend", "hard", ["svelte", "sveltekit"]),
    ("Tailwind CSS", "Frontend", "hard", ["tailwind", "tailwindcss", "tailwind css"]),
    ("Webpack / Vite", "Frontend", "hard", ["webpack", "vite", "rollup", "esbuild"]),
    ("React Query", "Frontend", "hard", ["react query", "tanstack query", "swr"]),
    ("Storybook", "Frontend", "hard", ["storybook"]),
    ("Design systems", "Frontend", "hard", ["design system", "component library"]),
    ("Accessibility", "Frontend", "hard", ["accessibility", "a11y", "wcag", "aria"]),
    (
        "Web performance",
        "Frontend",
        "hard",
        ["web performance", "core web vitals", "web vitals", "lighthouse", "bundle size"],
    ),
    ("Responsive design", "Frontend", "hard", ["responsive design", "responsive layout", "mobile-first"]),
    ("Server-side rendering", "Frontend", "hard", ["server-side rendering", "server side rendering", "ssr"]),
    ("Figma", "Frontend", "hard", ["figma"]),
    ("GraphQL", "Backend", "hard", ["graphql", "apollo"]),
    ("REST APIs", "Backend", "hard", ["rest api", "restful", "rest service", "rest endpoint"]),
    # ── Backend ──────────────────────────────────────────────────────────────
    ("Node.js", "Backend", "hard", ["node.js", "nodejs", "node js"]),
    ("Express", "Backend", "hard", ["express.js", "expressjs"]),
    ("FastAPI", "Backend", "hard", ["fastapi"]),
    ("Django", "Backend", "hard", ["django", "django rest framework"]),
    ("Flask", "Backend", "hard", ["flask"]),
    ("Spring Boot", "Backend", "hard", ["spring boot", "spring framework"]),
    ("Celery", "Backend", "hard", ["celery"]),
    ("Kafka", "Backend", "hard", ["kafka", "apache kafka"]),
    ("RabbitMQ", "Backend", "hard", ["rabbitmq", "message queue", "sqs"]),
    ("gRPC", "Backend", "hard", ["grpc", "protobuf", "protocol buffers"]),
    ("Microservices", "Backend", "hard", ["microservice", "service-oriented", "distributed system"]),
    ("WebSockets", "Backend", "hard", ["websocket", "socket.io"]),
    ("OAuth / OIDC", "Backend", "hard", ["oauth", "oauth2", "openid connect", "oidc", "jwt"]),
    ("Async I/O", "Backend", "hard", ["asyncio", "async/await", "asynchronous programming"]),
    ("API design", "Backend", "hard", ["api design", "openapi", "swagger"]),
    ("System design", "Backend", "hard", ["system design", "scalable system", "high-throughput", "low-latency"]),
    # ── Databases ────────────────────────────────────────────────────────────
    ("PostgreSQL", "Databases", "hard", ["postgresql", "postgres", "psql"]),
    ("MySQL", "Databases", "hard", ["mysql", "mariadb"]),
    ("MongoDB", "Databases", "hard", ["mongodb", "mongo", "mongoose"]),
    ("Redis", "Databases", "hard", ["redis", "memcached"]),
    ("Elasticsearch", "Databases", "hard", ["elasticsearch", "opensearch"]),
    ("DynamoDB", "Databases", "hard", ["dynamodb"]),
    ("Snowflake", "Databases", "hard", ["snowflake"]),
    ("BigQuery", "Databases", "hard", ["bigquery"]),
    ("SQLAlchemy", "Databases", "hard", ["sqlalchemy", "alembic"]),
    # ── Cloud & DevOps ───────────────────────────────────────────────────────
    ("AWS", "Cloud & DevOps", "hard", ["aws", "amazon web services", "ec2", "s3", "ecs", "eks"]),
    ("GCP", "Cloud & DevOps", "hard", ["gcp", "google cloud", "gke"]),
    ("Azure", "Cloud & DevOps", "hard", ["azure", "aks"]),
    ("Docker", "Cloud & DevOps", "hard", ["docker", "containerization", "containerized", "dockerfile"]),
    ("Kubernetes", "Cloud & DevOps", "hard", ["kubernetes", "k8s"]),
    ("Terraform", "Cloud & DevOps", "hard", ["terraform", "terragrunt", "pulumi"]),
    ("Ansible", "Cloud & DevOps", "hard", ["ansible"]),
    ("Helm", "Cloud & DevOps", "hard", ["helm", "helm chart"]),
    (
        "CI/CD",
        "Cloud & DevOps",
        "hard",
        ["ci/cd", "ci cd", "continuous integration", "continuous delivery", "continuous deployment"],
    ),
    ("GitHub Actions", "Cloud & DevOps", "hard", ["github actions"]),
    ("Jenkins", "Cloud & DevOps", "hard", ["jenkins", "gitlab ci", "circleci"]),
    ("Prometheus", "Cloud & DevOps", "hard", ["prometheus"]),
    ("Grafana", "Cloud & DevOps", "hard", ["grafana"]),
    ("Datadog", "Cloud & DevOps", "hard", ["datadog", "new relic", "sentry"]),
    ("Observability", "Cloud & DevOps", "hard", ["observability", "opentelemetry", "monitoring and alerting", "slo"]),
    ("Linux", "Cloud & DevOps", "hard", ["linux", "unix"]),
    ("Infrastructure as Code", "Cloud & DevOps", "hard", ["infrastructure as code", "iac"]),
    (
        "Incident response",
        "Cloud & DevOps",
        "hard",
        ["incident response", "incident management", "on-call", "postmortem"],
    ),
    ("SRE", "Cloud & DevOps", "hard", ["sre", "site reliability"]),
    ("Serverless", "Cloud & DevOps", "hard", ["serverless", "aws lambda", "cloud functions"]),
    ("Git", "Cloud & DevOps", "hard", ["git", "github", "gitlab", "version control"]),
    # ── Data & ML ────────────────────────────────────────────────────────────
    ("pandas", "Data & ML", "hard", ["pandas", "polars"]),
    ("NumPy", "Data & ML", "hard", ["numpy", "scipy"]),
    ("scikit-learn", "Data & ML", "hard", ["scikit-learn", "sklearn"]),
    ("PyTorch", "Data & ML", "hard", ["pytorch", "torch"]),
    ("TensorFlow", "Data & ML", "hard", ["tensorflow", "keras"]),
    ("XGBoost", "Data & ML", "hard", ["xgboost", "lightgbm", "catboost", "gradient boosting"]),
    (
        "Machine learning",
        "Data & ML",
        "hard",
        ["machine learning", "ml model", "predictive model", "supervised learning"],
    ),
    ("Deep learning", "Data & ML", "hard", ["deep learning", "neural network", "transformer model"]),
    ("NLP", "Data & ML", "hard", ["nlp", "natural language processing", "text classification"]),
    ("Computer vision", "Data & ML", "hard", ["computer vision", "image classification", "object detection"]),
    (
        "LLMs",
        "Data & ML",
        "hard",
        ["llm", "large language model", "fine-tuning", "fine-tuned", "rag", "retrieval-augmented"],
    ),
    (
        "Statistics",
        "Data & ML",
        "hard",
        [
            "statistics",
            "statistical modeling",
            "statistical analysis",
            "hypothesis testing",
            "bayesian",
            "regression analysis",
        ],
    ),
    (
        "A/B testing",
        "Data & ML",
        "hard",
        ["a/b test", "a/b testing", "ab testing", "experimentation", "experiment design"],
    ),
    ("Causal inference", "Data & ML", "hard", ["causal inference", "uplift model", "difference-in-differences"]),
    ("Feature engineering", "Data & ML", "hard", ["feature engineering", "feature store"]),
    ("Time series", "Data & ML", "hard", ["time series", "forecasting"]),
    ("Data visualization", "Data & ML", "hard", ["data visualization", "matplotlib", "seaborn", "plotly"]),
    ("Tableau", "Data & ML", "hard", ["tableau", "looker", "power bi", "metabase"]),
    ("Spark", "Data & ML", "hard", ["spark", "apache spark", "pyspark", "databricks"]),
    ("Airflow", "Data & ML", "hard", ["airflow", "dagster", "prefect"]),
    ("dbt", "Data & ML", "hard", ["dbt"]),
    ("MLOps", "Data & ML", "hard", ["mlops", "mlflow", "model deployment", "model serving", "kubeflow"]),
    ("Jupyter", "Data & ML", "hard", ["jupyter", "notebook"]),
    ("Hugging Face", "Data & ML", "hard", ["hugging face", "huggingface"]),
    ("ETL pipelines", "Data & ML", "hard", ["etl", "elt", "data pipeline"]),
    # ── Testing & Quality ────────────────────────────────────────────────────
    ("Jest", "Testing", "hard", ["jest", "vitest"]),
    ("React Testing Library", "Testing", "hard", ["react testing library", "testing library"]),
    ("Playwright", "Testing", "hard", ["playwright"]),
    ("Cypress", "Testing", "hard", ["cypress"]),
    ("pytest", "Testing", "hard", ["pytest", "unittest"]),
    (
        "Automated testing",
        "Testing",
        "hard",
        ["unit test", "unit testing", "integration test", "end-to-end test", "e2e test", "test coverage"],
    ),
    ("TDD", "Testing", "hard", ["tdd", "test-driven"]),
    ("Code review", "Practices", "hard", ["code review", "pull request review"]),
    ("Agile", "Practices", "hard", ["agile", "scrum", "kanban", "sprint"]),
    ("User research", "Practices", "hard", ["user research", "usability testing", "user interview"]),
    ("Prototyping", "Practices", "hard", ["prototyping", "prototype", "wireframe"]),
    # ── Soft skills ──────────────────────────────────────────────────────────
    ("Communication", "Soft skills", "soft", ["communication", "communicator", "communicate", "written and verbal"]),
    ("Leadership", "Soft skills", "soft", ["leadership", "tech lead", "team lead", "led a team", "led the", "led a"]),
    ("Mentoring", "Soft skills", "soft", ["mentor", "mentoring", "mentored", "mentorship", "coaching"]),
    (
        "Collaboration",
        "Soft skills",
        "soft",
        ["collaboration", "collaborative", "collaborated", "cross-functional", "partnered with"],
    ),
    (
        "Problem solving",
        "Soft skills",
        "soft",
        ["problem solving", "problem-solving", "problem solver", "troubleshooting"],
    ),
    ("Ownership", "Soft skills", "soft", ["ownership", "end-to-end ownership", "owned the", "self-starter"]),
    ("Stakeholder management", "Soft skills", "soft", ["stakeholder", "business partner"]),
    ("Presenting", "Soft skills", "soft", ["presentation", "presented", "public speaking", "storytelling"]),
    ("Adaptability", "Soft skills", "soft", ["adaptability", "adaptable", "fast-paced", "ambiguity"]),
    ("Attention to detail", "Soft skills", "soft", ["attention to detail", "detail-oriented", "pixel-perfect"]),
    ("Teamwork", "Soft skills", "soft", ["teamwork", "team player"]),
    ("Critical thinking", "Soft skills", "soft", ["critical thinking", "analytical thinking", "analytical skill"]),
]

# Regexes evaluated against original-case text for ambiguous short names.
CASE_SENSITIVE_PATTERNS: dict[str, list[str]] = {
    "Go": [r"(?<![A-Za-z])Go(?![A-Za-z\-'])(?!\s+(?:to|live|back|beyond|over|through)\b)"],
    "R": [r"(?<![A-Za-z&/.\-'])R(?![A-Za-z&/.\-'0-9])(?=\s*(?:,|\)|/|\band\b|\bor\b|$))"],
    "Express": [r"(?<![A-Za-z])Express(?![A-Za-z])(?!\s+(?:interest|delivery|shipping))"],
    "Node.js": [r"(?<![A-Za-z])Node(?![A-Za-z])"],
}

# Lines in a job description that introduce a "nice to have" block or mark a
# single line as optional.
PREFERRED_HEADER = (
    r"(nice[\s-]to[\s-]have|preferred|bonus|desirable|good[\s-]to[\s-]have|"
    r"pluses|extra credit|would be great|not required)"
)
REQUIRED_HEADER = (
    r"(requirement|required|must[\s-]have|qualification|what you.?ll need|"
    r"what we.?re looking for|you have|you bring|skills|responsibilit|"
    r"what you.?ll do|about you)"
)
PREFERRED_INLINE = r"(\(preferred\)|\bpreferred\b|\ba plus\b|\bbonus\b|nice to have|is a plus|ideally)"

# Specific tools that demonstrate a broader skill. If a JD asks for the skill on
# the right and the resume only names the tool on the left, it counts as a match
# (flagged as "implied" in the UI so reviewers can see the inference).
IMPLIES: dict[str, list[str]] = {
    "Next.js": ["React", "Server-side rendering"],
    "TypeScript": ["JavaScript"],
    "Redux": ["React"],
    "React Testing Library": ["Automated testing"],
    "Jest": ["Automated testing"],
    "Playwright": ["Automated testing"],
    "Cypress": ["Automated testing"],
    "pytest": ["Automated testing"],
    "Express": ["Node.js"],
    "FastAPI": ["Python", "REST APIs"],
    "Django": ["Python"],
    "Flask": ["Python"],
    "pandas": ["Python"],
    "scikit-learn": ["Python", "Machine learning"],
    "XGBoost": ["Machine learning"],
    "PyTorch": ["Deep learning", "Machine learning"],
    "TensorFlow": ["Deep learning", "Machine learning"],
    "Hugging Face": ["NLP", "Deep learning"],
    "PostgreSQL": ["SQL"],
    "MySQL": ["SQL"],
    "Snowflake": ["SQL"],
    "BigQuery": ["SQL"],
    "dbt": ["SQL", "ETL pipelines"],
    "Airflow": ["ETL pipelines"],
    "Spark": ["ETL pipelines"],
    "GitHub Actions": ["CI/CD"],
    "Jenkins": ["CI/CD"],
    "Terraform": ["Infrastructure as Code"],
    "Prometheus": ["Observability"],
    "Grafana": ["Observability"],
    "Datadog": ["Observability"],
    "Kubernetes": ["Docker"],
    "Helm": ["Kubernetes"],
    "Tableau": ["Data visualization"],
    "MLOps": ["Machine learning"],
}
