"""Project Analyzer component for CloudPilot AI.

Parses user project descriptions and extracts structured project attributes
using pattern matching and keyword heuristics.
"""

import re

from cloud_pilot_ai.models.models import ProjectProfile, ProjectType


class ProjectAnalyzer:
    """Analyzes raw project descriptions to extract structured attributes."""

    # Project type keyword mappings
    _PROJECT_TYPE_KEYWORDS: dict[ProjectType, list[str]] = {
        ProjectType.web_app: [
            "web app", "web application", "webapp", "website",
            "web platform", "web service", "web portal",
        ],
        ProjectType.mobile_backend: [
            "mobile app", "mobile backend", "mobile application",
            "android", "ios app", "react native", "flutter app",
        ],
        ProjectType.data_pipeline: [
            "data pipeline", "etl", "data processing",
            "data ingestion", "data flow", "batch processing",
            "data lake", "data warehouse",
        ],
        ProjectType.iot_platform: [
            "iot", "internet of things", "sensor", "device management",
            "connected devices", "smart devices", "embedded",
        ],
        ProjectType.ml_platform: [
            "machine learning", "ml platform", "ai platform",
            "deep learning", "model training", "inference",
            "neural network", "prediction",
        ],
        ProjectType.static_site: [
            "static site", "static website", "landing page",
            "blog", "portfolio site", "documentation site",
            "brochure site",
        ],
        ProjectType.api_service: [
            "api service", "rest api", "graphql api",
            "microservice", "api gateway", "api backend",
            "api endpoint", "api server",
        ],
    }

    def analyze(self, raw_description: str) -> ProjectProfile:
        """Analyze a raw project description and extract structured attributes.

        Args:
            raw_description: Free-text project description from the user.

        Returns:
            ProjectProfile with extracted attributes. Fields are null when
            the attribute cannot be confidently determined from the description.
        """
        if not raw_description or not raw_description.strip():
            return ProjectProfile()

        text = raw_description.strip()

        return ProjectProfile(
            project_name=self._extract_project_name(text),
            project_goal=self._extract_project_goal(text),
            project_type=self._extract_project_type(text),
            target_users=self._extract_target_users(text),
            expected_traffic=self._extract_expected_traffic(text),
            budget=self._extract_budget(text),
            timeline=self._extract_timeline(text),
            existing_technology=self._extract_existing_technology(text),
            user_proposed_solution=self._extract_user_proposed_solution(text),
        )

    def _extract_project_name(self, text: str) -> str | None:
        """Extract project name from description."""
        patterns = [
            r"(?:project\s+(?:name\s+is|called|named))\s+[\"']([^\"']+)[\"']",
            r"(?:project\s+(?:name\s+is|called|named))\s+(\S+)",
            r"(?:building|creating|developing)\s+(?:a\s+)?(?:project\s+(?:called|named)\s+)?[\"']([^\"']+)[\"']",
            r"(?:called|named)\s+[\"']([^\"']+)[\"']",
            r"(?:called|named)\s+(\S+)",
            r"(?:the\s+project\s+is)\s+[\"']([^\"']+)[\"']",
            r"(?:the\s+project\s+is)\s+(\S+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result = match.group(1).strip()
                if result:
                    return result
        return None

    def _extract_project_goal(self, text: str) -> str | None:
        """Extract project goal from description."""
        patterns = [
            r"(?:goal\s+is\s+to|aims?\s+to|purpose\s+is\s+to)\s+(.+?)(?:\.|$)",
            r"(?:want\s+to|need\s+to|trying\s+to)\s+(.+?)(?:\.|$)",
            r"(?:objective\s+is\s+to)\s+(.+?)(?:\.|$)",
            r"(?:goal\s+is|purpose\s+is)\s+(.+?)(?:\.|$)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result = match.group(1).strip()
                if result:
                    return result
        return None

    def _extract_project_type(self, text: str) -> ProjectType | None:
        """Identify project type from keywords in description."""
        text_lower = text.lower()
        for project_type, keywords in self._PROJECT_TYPE_KEYWORDS.items():
            for keyword in keywords:
                if keyword in text_lower:
                    return project_type
        return None

    def _extract_target_users(self, text: str) -> str | None:
        """Extract target users from description."""
        patterns = [
            r"(?:targeting|target\s+audience\s+is|target\s+users?\s+(?:are|is)|users?\s+(?:are|will\s+be))\s+(.+?)(?:\.|,|\s+with\s+|\s+and\s+(?:budget|timeline|deadline)|$)",
            r"(?:aimed\s+at|designed\s+for|built\s+for|intended\s+for)\s+(.+?)(?:\.|,|\s+with\s+|\s+and\s+(?:budget|timeline|deadline)|$)",
            r"(?:for)\s+(\d[\d,]*\s*(?:users?|customers?|clients?|people|members?))(?:\s|,|\.|$)",
            r"(?:for)\s+([^.,$]+?(?:users?|customers?|clients?|people|students?|developers?|businesses?|startups?|teams?|companies))(?:\s+with\s+|\.|,|$)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result = match.group(1).strip()
                # Filter out very short or likely false positive matches
                if result and len(result) > 2:
                    return result
        return None

    def _extract_expected_traffic(self, text: str) -> str | None:
        """Extract expected traffic/load from description."""
        patterns = [
            r"(\d[\d,]*\s*(?:users?|requests?|visitors?|hits?)\s*/\s*(?:month|day|hour|minute|second|sec))",
            r"(?:expect(?:ing)?|approximately|about|around)\s+(\d[\d,]*\s*(?:users?|requests?|visitors?|connections?)(?:\s*/\s*\w+)?)",
            r"(\d[\d,]*\s*(?:concurrent|active|daily|monthly)\s*(?:users?|connections?|requests?))",
            r"(?:traffic\s+(?:of|around|about|approximately))\s+(.+?)(?:\.|,|$)",
            r"(?:expect\s+)(.+?\s+traffic)",
            r"(?:for)\s+(\d[\d,]*\s*(?:users?|requests?|visitors?|connections?))(?:\s|,|\.|$)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result = match.group(1).strip()
                if result:
                    return result
        return None

    def _extract_budget(self, text: str) -> str | None:
        """Extract budget information from description."""
        patterns = [
            r"(?:budget\s+(?:is|of|around|approximately)?)\s*[:\s]*(.+?)(?:\.|,|$)",
            r"(?:can\s+spend)\s+(.+?)(?:\.|,|$)",
            r"([\$₹€£]\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:per|/)\s*(?:month|year|annually))?)",
            r"(\d[\d,]*(?:\.\d+)?\s*(?:dollars?|USD|INR|rupees?|EUR|euros?)(?:\s*(?:per|/)\s*(?:month|year|annually))?)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result = match.group(1).strip()
                if result:
                    return result
        return None

    def _extract_timeline(self, text: str) -> str | None:
        """Extract timeline/deadline from description."""
        patterns = [
            r"(?:deadline\s+is|due\s+(?:by|date\s+is))\s+(.+?)(?:\.|,|$)",
            r"(?:launch(?:ing)?\s+(?:in|by)|deliver(?:y)?\s+(?:in|by))\s+(.+?)(?:\.|,|$)",
            r"(?:within)\s+(\d+\s*(?:months?|weeks?|days?|years?))",
            r"(?:by)\s+((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})",
            r"(?:timeline\s+(?:is|of)?)\s*[:\s]*(.+?)(?:\.|,|$)",
            r"(?:complete(?:d)?\s+(?:in|by|within))\s+(.+?)(?:\.|,|$)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result = match.group(1).strip()
                if result:
                    return result
        return None

    def _extract_existing_technology(self, text: str) -> list[str] | None:
        """Extract existing technology stack from description."""
        # First try explicit stack patterns
        patterns = [
            r"(?:tech\s+stack|technology\s+stack|stack)\s*[:\s]+(.+?)(?:\.|$)",
            r"(?:(?:currently\s+)?using|built\s+with|written\s+in|developed\s+(?:with|in)|current\s+stack\s+(?:is|includes?))\s+(.+?)(?:\.|$)",
            r"(?:technologies?\s+(?:include|are|used))\s*[:\s]*(.+?)(?:\.|$)",
            r"(?:have\s+(?:a|an)\s+existing)\s+(.+?)(?:\s+(?:app|application|codebase|project))",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                raw = match.group(1).strip()
                if raw:
                    # Split on common separators
                    techs = re.split(r"[,;]\s*|\s+and\s+", raw)
                    techs = [t.strip() for t in techs if t.strip()]
                    if techs:
                        return techs

        # Fallback: detect known technology names in text
        known_techs = [
            "React", "Angular", "Vue", "Next.js", "Svelte",
            "Node.js", "Node", "Express", "Django", "Flask", "FastAPI",
            "Spring Boot", "Spring", "Rails", "Ruby on Rails",
            "Python", "Java", "Go", "Rust", "TypeScript", "JavaScript",
            "PostgreSQL", "MySQL", "MongoDB", "Redis", "DynamoDB",
            "Docker", "Kubernetes", "Terraform",
            "AWS Lambda", "S3", "EC2", "RDS", "ECS", "EKS",
            "React Native", "Flutter", "Swift", "Kotlin",
            "GraphQL", "REST", "gRPC",
            "Kafka", "RabbitMQ", "SQS",
            "Elasticsearch", "Nginx", "Apache",
        ]
        found = []
        text_lower = text.lower()
        for tech in known_techs:
            if tech.lower() in text_lower:
                # Verify it's a word boundary match to avoid false positives
                pattern = r"\b" + re.escape(tech) + r"\b"
                if re.search(pattern, text, re.IGNORECASE):
                    found.append(tech)

        return found if found else None

    def _extract_user_proposed_solution(self, text: str) -> str | None:
        """Extract user's proposed solution or architecture suggestion."""
        patterns = [
            r"(?:I\s+plan\s+to\s+use|my\s+solution\s+is|I\s+was\s+thinking\s+of|I\s+want\s+to\s+use)\s+(.+?)(?:\.|$)",
            r"(?:planning\s+to\s+use|thinking\s+of\s+using|considering\s+using|intend\s+to\s+use)\s+(.+?)(?:\.|$)",
            r"(?:my\s+(?:proposed|planned)\s+(?:solution|architecture|approach)\s+(?:is|involves|uses))\s+(.+?)(?:\.|$)",
            r"(?:I(?:'d|\s+would)\s+like\s+to\s+use)\s+(.+?)(?:\.|$)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result = match.group(1).strip()
                if result:
                    return result
        return None
