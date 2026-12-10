# Cumulative requester entry point — Draft/HOLD

Refs #512 #873. Separate successor of storage correction `ca3cdf9434d2a18aa7efb0d7d706880c4e2dc409`; exact requester donor `95edc0e32a43f7779cf6dd68046238c8c0c32392`. Eleven files under source/requester retain exact donor Git blobs; requester-web.cjs is a cumulative-only UI correction of donor blob `5b3edf9fc622923c837a098ca673dad649f3f9a9` (hide unpublished comparison links and remove stale href on review start/slot selection). The historical link-visibility correction was blob `f9e5a17d01ec47251d5c08c4e357fe36dcdab458`; the current opt-in successor blob `1a6051226121834f3457e8e06a9c5a8b68112e4d` is pinned by launch-requester.cjs; the integration/interaction source manifest and Python gate remain unchanged. No shared protocol/state adoption into v79.

With Node.js 22.16.0 from this directory:

    node launch.cjs requester --new delayed fine 2
    node launch.cjs requester --resume PATH_TO_CHECKPOINT.json

Open the printed loopback URL manually. Choose one action per slot; completed WAVs are available for manual low-volume audition. Save in the UI before stopping. Type stop and Enter to close. Resume creates a distinct output directory and replays the pin-checked checkpoint; no overwrite of original. Public ACK is not proof of delivery. Retrospective alternatives use separate synthetic evaluator evidence and local-policy suffixes.

Windows predecessor evidence covers native requester save/resume and storage. The cumulative distribution additionally gates ordinary browser playback, downloads, comparison readiness/navigation and both clean stops. The initial campaign exposed premature link visibility; the corrective campaign must pass before distribution. No physical, human, independent acceptance or power-loss durability claim. Registered execution is not a pass.

Experimental retry-aware suggestion: use the separate button to prefer ready first attempts, then ACKs over retries. The original Local suggestion and the retrospective comparison suffix policy are unchanged. Save/resume persists concrete actions in the original v2 format; it does not preserve which suggestion button was pressed. No acknowledgement authentication is added.
