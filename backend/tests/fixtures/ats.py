"""Réponses ATS au format réel (structure relevée le 2026-12-14), contenu fictif."""

GREENHOUSE = {
    "jobs": [
        {
            "id": 101,
            "title": "Senior Backend Engineer (Python)",
            "location": {"name": "Paris, France"},
            "absolute_url": "https://careers.exemple.com/jobs/101?gh_jid=101",
            "first_published": "2026-12-01T10:00:00-05:00",
            "updated_at": "2026-12-10T10:00:00-05:00",
            "content": "&lt;p&gt;Permanent role. You will build our APIs in Python.&lt;/p&gt;&lt;ul&gt;&lt;li&gt;Django&lt;/li&gt;&lt;/ul&gt;",
            "company_name": "Exemple",
        },
        {
            "id": 102,
            "title": "Account Executive",
            "location": {"name": "London, United Kingdom"},
            "absolute_url": "https://careers.exemple.com/jobs/102",
            "content": "Sales role in London.",
        },
        {
            "id": 103,
            "title": "Software Engineer",
            "location": {"name": "Dublin, Ireland; Paris, France"},
            "absolute_url": "https://careers.exemple.com/jobs/103",
            "content": "Join our platform team.",
        },
    ]
}

LEVER = [
    {
        "id": "aaa-1",
        "text": "Développeur Full Stack React / Node",
        "createdAt": 1796000000000,
        "categories": {
            "commitment": "CDI",
            "location": "Levallois-Perret",
            "allLocations": ["Levallois-Perret"],
        },
        "workplaceType": "hybrid",
        "descriptionPlain": "Rejoignez notre équipe produit.",
        "lists": [{"text": "Profil", "content": "<li>3 ans d'expérience</li>"}],
        "additionalPlain": "Avantages : tickets restaurant.",
        "hostedUrl": "https://jobs.lever.co/demo/aaa-1",
        "applyUrl": "https://jobs.lever.co/demo/aaa-1/apply",
        "salaryRange": {
            "min": 50000,
            "max": 60000,
            "currency": "EUR",
            "interval": "per-year-salary",
        },
    },
    {
        "id": "aaa-2",
        "text": "Stage Développeur Web",
        "createdAt": 1796000000000,
        "categories": {"commitment": "Internship", "location": "Paris, France"},
        "descriptionPlain": "Stage de 6 mois.",
        "hostedUrl": "https://jobs.lever.co/demo/aaa-2",
    },
]

ASHBY = {
    "jobs": [
        {
            "id": "u-1",
            "title": "Product Engineer",
            "location": "Paris",
            "secondaryLocations": [],
            "employmentType": "FullTime",
            "workplaceType": "OnSite",
            "isRemote": False,
            "isListed": True,
            "descriptionPlain": "Permanent contract (CDI). TypeScript, React.",
            "publishedAt": "2026-12-05T09:00:00.000+00:00",
            "jobUrl": "https://jobs.ashbyhq.com/demo/u-1",
            "applyUrl": "https://jobs.ashbyhq.com/demo/u-1/application",
            "address": {"postalAddress": {"addressLocality": "Paris", "addressCountry": "France"}},
            "compensation": {"compensationTierSummary": "€55K – €70K"},
        },
        {
            "id": "u-2",
            "title": "Freelance Backend Developer",
            "location": "Remote - France",
            "employmentType": "Contract",
            "isListed": True,
            "descriptionPlain": "Mission de 3 mois.",
            "jobUrl": "https://jobs.ashbyhq.com/demo/u-2",
        },
        {
            "id": "u-3",
            "title": "Hidden",
            "location": "Paris",
            "isListed": False,
            "descriptionPlain": "x",
            "jobUrl": "https://jobs.ashbyhq.com/demo/u-3",
        },
    ]
}
