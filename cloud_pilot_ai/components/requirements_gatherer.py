"""Requirements Gatherer component for CloudPilot AI.

Identifies information gaps in a ProjectProfile and generates targeted
follow-up questions filtered by project type relevance and sorted by priority.
"""

from cloud_pilot_ai.models.models import (
    GatheredRequirements,
    ProjectProfile,
    ProjectType,
    Question,
)

# Priority assignments for each category
_CATEGORY_PRIORITY: dict[str, str] = {
    "expected_users": "high",
    "monthly_budget": "high",
    "region": "high",
    "performance_requirements": "high",
    "database_preference": "high",
    "processing_mode": "medium",
    "authentication": "medium",
    "data_sensitivity": "medium",
    "high_availability": "medium",
    "payment_integration": "low",
    "file_uploads": "low",
    "notifications": "low",
    "compliance": "low",
    "disaster_recovery": "low",
}

# Categories that are universally relevant to all project types
_UNIVERSAL_CATEGORIES: set[str] = {
    "expected_users",
    "monthly_budget",
    "region",
    "database_preference",
    "data_sensitivity",
    "compliance",
    "high_availability",
}

# Categories relevant to specific project types only
_TYPE_SPECIFIC_RELEVANCE: dict[str, set[ProjectType]] = {
    "performance_requirements": {
        ProjectType.web_app,
        ProjectType.mobile_backend,
        ProjectType.data_pipeline,
        ProjectType.iot_platform,
        ProjectType.ml_platform,
        ProjectType.api_service,
    },
    "payment_integration": {
        ProjectType.web_app,
        ProjectType.mobile_backend,
        ProjectType.api_service,
    },
    "file_uploads": {
        ProjectType.web_app,
        ProjectType.mobile_backend,
        ProjectType.ml_platform,
    },
    "notifications": {
        ProjectType.web_app,
        ProjectType.mobile_backend,
        ProjectType.iot_platform,
    },
    "processing_mode": {
        ProjectType.data_pipeline,
        ProjectType.iot_platform,
        ProjectType.ml_platform,
    },
    "authentication": {
        ProjectType.web_app,
        ProjectType.mobile_backend,
        ProjectType.api_service,
        ProjectType.ml_platform,
    },
    "disaster_recovery": {
        ProjectType.web_app,
        ProjectType.mobile_backend,
        ProjectType.data_pipeline,
        ProjectType.iot_platform,
        ProjectType.ml_platform,
        ProjectType.api_service,
    },
}

# Question templates for each category
_QUESTION_TEMPLATES: dict[str, str] = {
    "expected_users": (
        "How many users do you expect to use this system "
        "(e.g., concurrent users, monthly active users)?"
    ),
    "monthly_budget": (
        "What is your monthly AWS budget for this project?"
    ),
    "region": (
        "Which AWS region do you prefer for deployment "
        "(e.g., ap-south-1 for India, us-east-1 for US)?"
    ),
    "performance_requirements": (
        "What are your performance requirements "
        "(e.g., response time, throughput, latency targets)?"
    ),
    "database_preference": (
        "Do you have a preference for database type "
        "(e.g., relational, NoSQL, in-memory, graph)?"
    ),
    "processing_mode": (
        "Does your system need real-time processing, batch processing, or both?"
    ),
    "authentication": (
        "What authentication method do you need "
        "(e.g., email/password, social login, SSO, API keys)?"
    ),
    "data_sensitivity": (
        "How sensitive is the data your application will handle "
        "(low, medium, or high)?"
    ),
    "high_availability": (
        "Do you need high availability with multi-AZ deployment?"
    ),
    "payment_integration": (
        "Does your application need payment integration "
        "(e.g., Stripe, Razorpay)?"
    ),
    "file_uploads": (
        "Does your application need to handle file uploads "
        "(e.g., images, documents, large files)?"
    ),
    "notifications": (
        "What notification channels do you need "
        "(e.g., email, SMS, push notifications, in-app)?"
    ),
    "compliance": (
        "Are there any compliance requirements your system must meet "
        "(e.g., HIPAA, PCI-DSS, GDPR, DPDP Act)?"
    ),
    "disaster_recovery": (
        "What are your disaster recovery expectations "
        "(e.g., RTO/RPO targets, backup frequency)?"
    ),
}

# Relevance reasons for each category
_RELEVANCE_REASONS: dict[str, str] = {
    "expected_users": (
        "User count determines compute capacity, scaling strategy, "
        "and cost planning."
    ),
    "monthly_budget": (
        "Budget constraints drive service selection and architecture "
        "trade-offs."
    ),
    "region": (
        "Region selection affects latency, compliance, and available services."
    ),
    "performance_requirements": (
        "Performance targets influence caching strategy, CDN usage, "
        "and compute sizing."
    ),
    "database_preference": (
        "Database choice impacts data modeling, query patterns, "
        "and scaling approach."
    ),
    "processing_mode": (
        "Processing mode determines whether to use streaming services, "
        "batch jobs, or a hybrid approach."
    ),
    "authentication": (
        "Authentication requirements affect identity provider selection "
        "and security architecture."
    ),
    "data_sensitivity": (
        "Data sensitivity level drives encryption, access control, "
        "and compliance decisions."
    ),
    "high_availability": (
        "High availability needs determine multi-AZ deployment "
        "and redundancy strategy."
    ),
    "payment_integration": (
        "Payment processing requires PCI compliance and specific "
        "security controls."
    ),
    "file_uploads": (
        "File handling requirements influence storage selection "
        "and upload architecture."
    ),
    "notifications": (
        "Notification needs determine messaging service selection "
        "and delivery architecture."
    ),
    "compliance": (
        "Compliance requirements constrain service selection and "
        "add security controls."
    ),
    "disaster_recovery": (
        "DR requirements define backup strategy, replication, "
        "and failover architecture."
    ),
}

# Mapping from profile fields to question categories
_PROFILE_FIELD_TO_CATEGORY: dict[str, str] = {
    "target_users": "expected_users",
    "budget": "monthly_budget",
    "expected_traffic": "performance_requirements",
}


# Priority ordering for sorting
_PRIORITY_ORDER: dict[str, int] = {
    "high": 0,
    "medium": 1,
    "low": 2,
}


class RequirementsGatherer:
    """Identifies information gaps and generates targeted follow-up questions."""

    def gather(
        self, profile: ProjectProfile, project_type: ProjectType
    ) -> list[Question]:
        """Generate follow-up questions for missing information.

        Evaluates the profile for null/missing fields, filters questions
        by project type relevance, and sorts by priority.

        Args:
            profile: The extracted project profile with possible null fields.
            project_type: The identified project type for relevance filtering.

        Returns:
            A list of Question objects sorted by priority (high → medium → low).
        """
        missing_categories = self._identify_missing_categories(profile)
        relevant_categories = self._filter_by_relevance(
            missing_categories, project_type
        )
        questions = self._generate_questions(relevant_categories)
        return self._sort_by_priority(questions)

    def _identify_missing_categories(
        self, profile: ProjectProfile
    ) -> set[str]:
        """Determine which requirement categories have missing information.

        Checks both ProjectProfile fields and GatheredRequirements fields
        to find categories that correspond to null values.
        """
        missing: set[str] = set()

        # Check profile fields that map to requirement categories
        if profile.target_users is None:
            missing.add("expected_users")
        if profile.budget is None:
            missing.add("monthly_budget")
        if profile.expected_traffic is None:
            missing.add("performance_requirements")

        # All GatheredRequirements fields are initially missing since
        # they haven't been gathered yet. We add all categories that
        # don't already have info from the profile.
        gathered_fields = GatheredRequirements.model_fields
        for field_name in gathered_fields:
            # Skip fields that are already covered by profile field mapping
            if field_name in ("expected_users", "monthly_budget", "performance_requirements"):
                if field_name not in missing:
                    continue
            elif field_name == "region":
                missing.add("region")
            elif field_name == "processing_mode":
                missing.add("processing_mode")
            elif field_name == "authentication":
                missing.add("authentication")
            elif field_name == "payment_integration":
                missing.add("payment_integration")
            elif field_name == "file_uploads":
                missing.add("file_uploads")
            elif field_name == "notifications":
                missing.add("notifications")
            elif field_name == "database_preference":
                missing.add("database_preference")
            elif field_name == "data_sensitivity":
                missing.add("data_sensitivity")
            elif field_name == "compliance":
                missing.add("compliance")
            elif field_name == "high_availability":
                missing.add("high_availability")
            elif field_name == "disaster_recovery":
                missing.add("disaster_recovery")

        return missing

    def _filter_by_relevance(
        self, categories: set[str], project_type: ProjectType
    ) -> set[str]:
        """Filter categories to only those relevant to the project type."""
        relevant: set[str] = set()

        for category in categories:
            if category in _UNIVERSAL_CATEGORIES:
                relevant.add(category)
            elif category in _TYPE_SPECIFIC_RELEVANCE:
                if project_type in _TYPE_SPECIFIC_RELEVANCE[category]:
                    relevant.add(category)
            # If a category is not in universal or type-specific, skip it

        return relevant

    def _generate_questions(self, categories: set[str]) -> list[Question]:
        """Create Question objects for each relevant missing category."""
        questions: list[Question] = []

        for category in categories:
            if category in _QUESTION_TEMPLATES:
                questions.append(
                    Question(
                        category=category,
                        question_text=_QUESTION_TEMPLATES[category],
                        priority=_CATEGORY_PRIORITY.get(category, "low"),
                        relevance_reason=_RELEVANCE_REASONS.get(
                            category, "Required for architecture decisions."
                        ),
                    )
                )

        return questions

    def _sort_by_priority(self, questions: list[Question]) -> list[Question]:
        """Sort questions by priority: high → medium → low."""
        return sorted(
            questions, key=lambda q: _PRIORITY_ORDER.get(q.priority, 3)
        )
