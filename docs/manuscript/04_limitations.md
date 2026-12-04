# Limitations

A page-processing error ends the run with a nonzero exit status and
leaves completed downloads in place. The failed/skipped counter counts
each unsuccessful listing entry once. A later run starts at page one.
Only a completed image transfer replaces a file with the same name.

The archive captures selected fields from a public API response. It omits
other material such as album organization and photo comments. Listing
contents and download availability can change between or during runs.
Credentials and download permissions can also affect what can be
retrieved. The workflow diagram summarizes control flow from source code.
No live-archive coverage or performance measurement is presented here.
