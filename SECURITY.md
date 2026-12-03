# Security and report handling

The CLI reads local TOML, JSON and JUnit XML. It parses XML without DTDs and applies size and nesting limits per XML file. Resolved report paths must stay under the configured root. HTML escapes test data and restricts scripts with a content security policy. The GitHub Action carries user-supplied settings into the fixed runner through environment variables. Run it with a read-only token.

The total number of reports, test identities and differences affects memory use. Give CI jobs appropriate time and memory limits, restrict artifact access and review the baseline separately from candidate changes. Test names are included in reports. Scrub private paths and identifiers before sharing fixtures.

For sensitive findings, use the maintainer contact method on the [GitHub profile](https://github.com/winzysss) if available. If no private route is listed, open an issue asking for a private contact channel and leave out the sensitive details. Public non-sensitive parser bugs can use the normal issue form. [Baseline review guide](docs/reviewing-baselines.md)
