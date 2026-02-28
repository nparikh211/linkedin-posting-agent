"""
Content theme definitions and keyword sets used by the scorer and generator.
"""

from dataclasses import dataclass, field


@dataclass
class Theme:
    id: str
    name: str
    priority: int          # 1 = highest
    keywords: list[str]
    hashtags: list[str]
    subreddits: list[str] = field(default_factory=list)
    hn_keywords: list[str] = field(default_factory=list)
    news_queries: list[str] = field(default_factory=list)


THEMES: list[Theme] = [
    Theme(
        id="offshore_staffing",
        name="Offshore Staffing & Global Hiring",
        priority=1,
        keywords=[
            "offshore staffing", "offshore hiring", "global talent", "nearshore",
            "Philippines talent", "India engineers", "offshore team",
            "global workforce", "international hiring", "staff augmentation",
            "outsourcing", "offshore development", "remote talent",
        ],
        hashtags=[
            "#OffshoreTalent", "#GlobalTalent", "#StaffAugmentation",
            "#Outsourcing", "#ScaleYourTeam",
        ],
        subreddits=["r/startups", "r/SaaS", "r/Entrepreneur"],
        hn_keywords=["offshore", "outsourcing", "global team", "staff augmentation"],
        news_queries=[
            "offshore staffing 2025", "global hiring trends",
            "staff augmentation saas", "Philippines outsourcing",
        ],
    ),
    Theme(
        id="ai_automation",
        name="AI & Automation Trends",
        priority=2,
        keywords=[
            "AI agent", "AI automation", "artificial intelligence workforce",
            "AI center of excellence", "LLM", "generative AI", "AI engineer",
            "machine learning ops", "AI tooling", "agentic AI",
            "AI-powered hiring", "automation workflow",
        ],
        hashtags=[
            "#AIAutomation", "#AIEngineering", "#FutureOfWork",
            "#GenerativeAI", "#AIAgents",
        ],
        subreddits=["r/artificial", "r/MachineLearning", "r/startups"],
        hn_keywords=["LLM", "AI agent", "generative AI", "automation", "GPT"],
        news_queries=[
            "AI automation workforce 2025", "AI center of excellence",
            "AI engineering teams", "agentic AI enterprise",
        ],
    ),
    Theme(
        id="future_of_work",
        name="Future of Work & Remote Teams",
        priority=3,
        keywords=[
            "remote work", "distributed teams", "async work", "remote-first",
            "work from anywhere", "hybrid work", "distributed workforce",
            "timezone overlap", "remote culture", "digital nomad",
            "global remote team",
        ],
        hashtags=[
            "#RemoteWork", "#FutureOfWork", "#DistributedTeams",
            "#AsyncWork", "#RemoteFirst",
        ],
        subreddits=["r/remotework", "r/digitalnomad", "r/startups"],
        hn_keywords=["remote work", "distributed team", "async", "work from home"],
        news_queries=[
            "remote work trends 2025", "distributed team management",
            "async work best practices",
        ],
    ),
    Theme(
        id="cost_optimization",
        name="Cost Optimization & Scaling",
        priority=4,
        keywords=[
            "cost optimization", "runway extension", "lean operations",
            "cost savings", "burn rate", "efficient scaling", "cost reduction",
            "do more with less", "operational efficiency", "headcount planning",
            "cost-effective hiring", "budget optimization",
        ],
        hashtags=[
            "#CostOptimization", "#ScaleYourTeam", "#LeanOps",
            "#StartupGrowth", "#Efficiency",
        ],
        subreddits=["r/startups", "r/SaaS", "r/Entrepreneur"],
        hn_keywords=["cost cutting", "efficiency", "burn rate", "runway", "lean"],
        news_queries=[
            "startup cost optimization 2025", "SaaS efficiency",
            "tech company cost reduction", "hiring cost savings",
        ],
    ),
    Theme(
        id="saas_industry",
        name="SaaS Industry News",
        priority=5,
        keywords=[
            "SaaS funding", "SaaS growth", "B2B software", "enterprise SaaS",
            "SaaS layoffs", "SaaS hiring", "cloud software", "PLG",
            "product-led growth", "SaaS metrics", "ARR growth",
        ],
        hashtags=[
            "#SaaS", "#B2BSaaS", "#TechHiring", "#StartupLife",
            "#ProductLedGrowth",
        ],
        subreddits=["r/SaaS", "r/startups", "r/Entrepreneur"],
        hn_keywords=["SaaS", "B2B", "startup funding", "ARR", "enterprise software"],
        news_queries=[
            "SaaS funding 2025", "SaaS layoffs", "B2B software growth",
            "enterprise SaaS trends",
        ],
    ),
    Theme(
        id="hiring_challenges",
        name="Hiring Challenges",
        priority=6,
        keywords=[
            "talent shortage", "hiring freeze", "recruiting challenges",
            "tech talent gap", "time to hire", "US salary inflation",
            "engineer shortage", "hard to hire", "talent war",
            "recruiting difficulty", "open roles", "unfilled positions",
        ],
        hashtags=[
            "#TechHiring", "#Recruiting", "#TalentAcquisition",
            "#HiringChallenges", "#TalentShortage",
        ],
        subreddits=["r/recruiting", "r/cscareerquestions", "r/startups"],
        hn_keywords=["hiring", "talent shortage", "recruiting", "engineer shortage"],
        news_queries=[
            "tech hiring freeze 2025", "talent shortage technology",
            "recruiting challenges SaaS", "time to hire technology",
        ],
    ),
]

# Quick lookup by theme ID
THEME_MAP: dict[str, Theme] = {t.id: t for t in THEMES}

# All keywords flat (for fast scanning)
ALL_KEYWORDS: list[tuple[str, str]] = [
    (kw.lower(), t.id) for t in THEMES for kw in t.keywords
]

# LinkedIn hashtags to monitor
LINKEDIN_HASHTAGS: list[str] = [
    "#OffshoreTalent", "#RemoteWork", "#FutureOfWork", "#AIAutomation",
    "#SaaS", "#TechHiring", "#GlobalTalent", "#CostOptimization",
    "#ScaleYourTeam", "#AIEngineering", "#Outsourcing", "#StaffAugmentation",
]

# Subreddits to scrape
TARGET_SUBREDDITS: list[str] = [
    "startups", "SaaS", "remotework", "artificial", "Entrepreneur",
]
