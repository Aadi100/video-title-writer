"""video-title-writer: titles, descriptions and tags for YouTube videos, with any AI and a built-in no-AI fallback."""
from .writer import (TitleWriter, TitlesResult, DescriptionResult, TagsResult, PackageResult, format_credits, parse_json)
from .rules import (check_title, repair_title, clean_title, clean_tags, clean_about, clean_hook, hashtags_from, tags_length,
                    TITLE_MAX, DESCRIPTION_MAX, TAGS_MAX_CHARS)
from .fallback import fallback_titles, fallback_tags

__all__ = ["TitleWriter", "TitlesResult", "DescriptionResult", "TagsResult", "PackageResult", "format_credits", "parse_json",
           "check_title", "repair_title", "clean_title", "clean_tags", "clean_about", "clean_hook", "hashtags_from", "tags_length",
           "fallback_titles", "fallback_tags", "TITLE_MAX", "DESCRIPTION_MAX", "TAGS_MAX_CHARS"]
__version__ = "0.2.0"
