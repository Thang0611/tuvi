// Next's server declarations reference these global types. TS 5.9 only
// exposes them through Node's URL module, unlike newer DOM libraries.
type URLPatternInput = string | import("node:url").URLPatternInit;
type URLPatternOptions = import("node:url").URLPatternOptions;
