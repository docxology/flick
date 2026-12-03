# Maintaining the Flick manuscript

Follow the [source and build guide](README.md) for section order, the pinned
Template revision, and render validation. Keep the numbered sections
consistent with [flickr_scraper.py](../../flickr_scraper.py), especially
account lookup, pagination, size priority, and sidecar error handling.
The workflow figure describes control flow from source.

Edit the [Graphviz source](assets/archive-workflow.dot) and regenerate
[the PNG](assets/archive-workflow.png) together when changing the figure.
Use the commands in the source and build guide to stage the PNG and build
the PDF in a fresh checkout. Review the combined PDF for the figure,
references, and limitations. Keep generated render output in `output/`.
The documented build runs offline with the installed renderer and figure.
