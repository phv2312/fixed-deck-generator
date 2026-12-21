from typing import ClassVar

from decks.api.openapi import RouteDoc


class PublishDocs:
    HOLDS: ClassVar[RouteDoc] = RouteDoc(
        "List what stops the publish",
        "Check the current deck: stand-in slides, layout errors, slides that Chrome or the "
        "reviewer could not judge, blocking findings and running writers. No model is called.",
    )
    OVERRIDE: ClassVar[RouteDoc] = RouteDoc(
        "Let a soft hold pass",
        "Keep the decision of the user for this version of the slide. A change of the slide "
        "brings the hold back.",
    )
    REVIEW: ClassVar[RouteDoc] = RouteDoc(
        "Review the changed slides",
        "Ask the reviewer about each slide that has no verdict for its version, for example "
        "after an edit by hand. No slide is written. It costs tokens, also when the review "
        "during writing is turned off. While writers run, nothing is reviewed. Return the holds.",
    )
    PUBLISH: ClassVar[RouteDoc] = RouteDoc(
        "Publish the deck",
        "Publish the revision that the user approved, as one page that does not change with "
        "the deck. It takes the place of the publication before. A revision that is already "
        "published is returned as it is.",
    )
    PUBLICATION: ClassVar[RouteDoc] = RouteDoc(
        "Read the publication", "Return what was published last, or null."
    )
    PAGE: ClassVar[RouteDoc] = RouteDoc(
        "Open the published deck", "Return the published page with every slide."
    )
