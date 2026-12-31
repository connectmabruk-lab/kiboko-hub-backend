from ..extensions import db
from ..models import HomepageContent, Rate, Service, SiteSettings

SEED_SERVICES = [
    {
        "title": "Website Development",
        "category": "Web & product",
        "description": "High-performance, responsive websites designed to attract customers, establish credibility and convert visitors into clients.",
        "features": ["Responsive design", "SEO foundations", "Performance optimization"],
        "icon": "globe",
    },
    {
        "title": "Mobile App Development",
        "category": "Mobile products",
        "description": "Powerful Android and iOS applications designed to simplify operations, connect users and transform business ideas into digital products.",
        "features": ["Android & iOS", "Product design", "API integration"],
        "icon": "mobile",
    },
    {
        "title": "Cybersecurity",
        "category": "Security engineering",
        "description": "Protecting digital infrastructure, applications and business information through security-focused engineering and risk management.",
        "features": ["Secure development", "Risk reviews", "Practical guidance"],
        "icon": "shield",
    },
    {
        "title": "Digital Marketing",
        "category": "Growth & visibility",
        "description": "Helping businesses grow their online presence through strategic digital campaigns, search visibility and customer engagement.",
        "features": ["Search visibility", "Campaign planning", "Customer engagement"],
        "icon": "megaphone",
    },
    {
        "title": "Branding and Creativity",
        "category": "Identity & design",
        "description": "Building memorable brands through thoughtful visual identities, graphic design and creative digital experiences.",
        "features": ["Visual identity", "Graphic design", "Art direction"],
        "icon": "palette",
    },
    {
        "title": "Technology and Strategy",
        "category": "Engineering & advice",
        "description": "Helping organizations identify opportunities, modernize their operations and make smarter technology decisions.",
        "features": ["Technology planning", "Digital transformation", "Product strategy"],
        "icon": "compass",
    },
    {
        "title": "Software and Digital Solutions",
        "category": "Custom software",
        "description": "Custom-built systems, business platforms, automation and software integrations designed around real operational needs.",
        "features": ["Business platforms", "Workflow automation", "System integrations"],
        "icon": "code",
    },
]

SEED_CONTENT = {
    "hero_eyebrow": "KIBOKO HUB TECHNOLOGIES",
    "hero_headline": "Where Nature Meets Innovation.",
    "hero_description": "We design and develop intelligent digital solutions that help businesses grow, connect and thrive in an ever-changing world.",
    "hero_image": "/assets/forest-hero.jpg",
    "profile_headline": "Technology Inspired by Nature. Built for Progress.",
    "profile_description": "At Kiboko Hub, we believe technology should do more than solve problems. It should create opportunities, empower businesses and make everyday experiences better. Inspired by the resilience and intelligence of the natural world, we combine creativity, engineering and strategic thinking to build digital solutions that help businesses thrive. From websites and mobile applications to custom software and digital transformation, we turn ambitious ideas into practical, scalable technology.",
    "mission_statement": "To empower individuals and businesses through intelligent, accessible and impactful digital solutions.",
    "vision_statement": "To become a trusted technology partner driving innovation, growth and digital transformation across Africa and beyond.",
    "company_values": ["Innovation", "Integrity", "Creativity", "Reliability", "Sustainability", "Excellence"],
}

SEED_RATES = [
    {
        "name": "Bronze",
        "tier": "Starter",
        "category": "Web development",
        "pricing_type": "range",
        "price_label": "KSh 16,000–30,000",
        "positioning": "For individuals and small businesses ready to establish a professional digital presence.",
        "description": "A polished foundation for your business online.",
        "benefits": [
            "Professional responsive website",
            "Up to five standard pages",
            "Mobile-friendly design",
            "Contact form integration",
            "Basic SEO setup",
            "Social media integration",
            "Basic performance optimization",
            "30 days of post-launch support",
        ],
        "conditions": "Final quotations depend on project scope, functionality and requirements.",
        "action_label": "GET STARTED",
        "sort_order": 0,
    },
    {
        "name": "Silver",
        "tier": "Business Growth",
        "category": "Web development",
        "pricing_type": "range",
        "price_label": "KSh 30,000–50,000",
        "positioning": "For growing businesses ready to attract more customers and improve their digital operations.",
        "description": "More flexibility and capability for your next stage of growth.",
        "benefits": [
            "Everything in Bronze",
            "More advanced website functionality",
            "Custom UI/UX design",
            "Enhanced SEO configuration",
            "CMS or content management where applicable",
            "Analytics integration",
            "Enhanced performance optimization",
            "60 days of maintenance",
            "Basic digital marketing consultation",
            "Priority support",
        ],
        "conditions": "Final quotations depend on project scope, functionality and requirements.",
        "action_label": "CHOOSE SILVER",
        "sort_order": 1,
    },
    {
        "name": "Gold",
        "tier": "Premium Solutions",
        "category": "Digital solutions",
        "pricing_type": "custom",
        "price_label": "KSh 100,000+",
        "positioning": "For ambitious businesses seeking powerful digital platforms and long-term technology partnerships.",
        "description": "A tailored engagement for ambitious digital products.",
        "benefits": [
            "Custom website or mobile application development",
            "Advanced UI/UX design",
            "Custom business functionality",
            "API integrations",
            "Advanced security implementation",
            "Performance optimization",
            "SEO and digital marketing launch strategy",
            "Three months of maintenance",
            "Three months of technical support",
            "Priority technical assistance",
            "Dedicated project consultation",
        ],
        "conditions": "Custom scope and quotation.",
        "action_label": "GO PREMIUM",
        "featured": True,
        "sort_order": 2,
    },
]

LEGACY_DEFAULT_CONTENT = {
    "hero_eyebrow": "INDEPENDENT DIGITAL STUDIO · NAIROBI & EVERYWHERE",
    "hero_headline": "A greener way to think digital.",
    "hero_description": "We create thoughtful digital experiences for people shaping a better tomorrow.",
    "profile_headline": "Good things happen when nature meets technology.",
    "profile_description": "We are an independent digital studio partnering with people who want to move ideas forward. We bring design, technology and a little curiosity together to make digital things that feel considered, useful and alive.",
    "mission_statement": "Make technology feel more human, more useful and more connected to the world around us.",
}

LEGACY_SERVICE_MIGRATION = {
    "Digital experiences": "Website Development",
    "Brand & creative": "Branding and Creativity",
    "Technology & strategy": "Technology and Strategy",
}


def seed_public_data() -> None:
    for old_title, new_title in LEGACY_SERVICE_MIGRATION.items():
        existing = Service.query.filter_by(title=old_title).first()
        replacement = next(item for item in SEED_SERVICES if item["title"] == new_title)
        if existing and existing.description in {
            "Beautiful, intuitive websites and platforms that turn complex ideas into clear, memorable experiences.",
            "Distinctive identities and visual systems that give ambitious ideas a voice and a sense of place.",
            "Thoughtful engineering and practical strategy to make your next big step feel possible.",
        }:
            for field, value in replacement.items():
                setattr(existing, field, value)

    existing_service_titles = {item.title for item in Service.query.all()}
    for index, item in enumerate(SEED_SERVICES):
        if item["title"] not in existing_service_titles:
            db.session.add(Service(sort_order=index, **item))

    existing_rate_names = {item.name for item in Rate.query.all()}
    for item in SEED_RATES:
        if item["name"] not in existing_rate_names:
            db.session.add(Rate(**item))

    content = HomepageContent.query.first()
    if content is None:
        db.session.add(HomepageContent(**SEED_CONTENT))
    else:
        for field, old_value in LEGACY_DEFAULT_CONTENT.items():
            if getattr(content, field) == old_value:
                setattr(content, field, SEED_CONTENT[field])
        content.vision_statement = content.vision_statement or SEED_CONTENT["vision_statement"]
        content.company_values = content.company_values or SEED_CONTENT["company_values"]

    if SiteSettings.query.first() is None:
        from flask import current_app

        db.session.add(
            SiteSettings(
                contact_email=current_app.config.get("CONTACT_EMAIL", ""),
                location="Nairobi, Kenya · Serving clients across Africa and beyond",
                instagram_url=current_app.config.get("INSTAGRAM_URL", ""),
                linkedin_url=current_app.config.get("LINKEDIN_URL", ""),
                footer_tagline="Rooted in creativity. Powered by technology. Built for the future.",
                seo_title="Kiboko Hub | Software Development, Web Design & Digital Innovation",
                seo_description=(
                    "Kiboko Hub builds modern websites, mobile applications, custom software "
                    "and digital solutions that help businesses grow."
                ),
            )
        )

    db.session.commit()
