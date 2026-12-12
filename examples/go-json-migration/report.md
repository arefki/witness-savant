# Witness report

Atlas of six cross-file v1-to-v2 hazards: case-fold delimiter drift, invalid-UTF8 duplicate collisions, nil composite marshaling, byte-array wire format, recursive `string` tags, and merge semantics. Each is backed by implementation or option code plus differential tests.

Accepted 5 findings; rejected 1. Citations verified 11/12.

## Case-insensitive matching ignores delimiters in v2

With case-insensitive matching, v2 folds away underscores and dashes so "fizz_buzz" can match "fizzBuzz"; v1 uses EqualFold. Set MatchCaseSensitiveDelimiter to restore v1 matching.

**Why it matters:** Snake_case or kebab-case input can silently populate a different struct field than v1, or turn an unknown field into a known one.

- `encoding/json/v2/fields.go:376` — `if !flags.Get(jsonflags.MatchCaseSensitiveDelimiter) || strings.EqualFold(string(name), f.name) {`
- `encoding/json/v2_diff_test.go:89` — `"fizz_buzz": onlyV2, // case-insensitivity in v2 ignores dashes and underscores`

## AllowInvalidUTF8 does not prevent duplicate-name errors

Distinct invalid byte strings can both mangle to U+FFFD. Under v2's default duplicate-name rejection, the second one errors even with AllowInvalidUTF8; v1 accepts both. Also set AllowDuplicateNames to preserve v1.

**Why it matters:** A map keyed by raw bytes may fail to marshal or unmarshal after enabling only the UTF-8 compatibility option.

- `encoding/json/jsontext/state_test.go:331` — `insert{`"` + "\xff" + `"`, false}, // mangles as Unicode replacement character`
- `encoding/json/v2/arshal_test.go:962` — `wantErr: newDuplicateNameError("", []byte(`"�"`), len64(`{"�":"",`)),`

## Nil maps and slices change from null to empty composites

v2 marshals nil maps and slices as {} or [], whereas v1 emits null. Without FormatNilMapAsNull or FormatNilSliceAsNull, round trips lose the null-vs-empty distinction.

**Why it matters:** Consumers that treat null as absent may now see an empty object or array and process it as present.

- `encoding/json/v2_options.go:54` — `//     In contrast, v2 marshals a nil Go slice or Go map as`
- `encoding/json/v2_diff_test.go:499` — `"v2": `[{"B":"","S":[],"M":{}},{"B":"","S":[],"M":{}}]`, // v2 emits nil slices and maps as empty JSON objects and arrays`

## Byte arrays switch from numeric arrays to base64 strings

A Go [N]byte marshals as a JSON array of numbers in v1, but as a base64 JSON string in v2. Use FormatByteArrayAsArray or the field tag format:array to preserve the v1 wire format.

**Why it matters:** Wire-format changes break peers and stored data even though the Go type is unchanged.

- `encoding/json/v2_options.go:68` — `//     In contrast, in v2 a Go byte array is represented as a Base64-encoded JSON string.`
- `encoding/json/v2_diff_test.go:571` — `"v2": `"AQIDBA=="`,`

## The string tag is shallow in v1 but recursive for numbers in v2

v1's `string` tag quotes only top-level bools, strings, and numbers; v2 applies it recursively to numbers inside maps, slices, structs, and interfaces. Nested numeric fields therefore change between quoted and unquoted.

**Why it matters:** Mixed schemas can pass v1 and fail v2, or vice versa, because nested numbers are expected in a different JSON form.

- `encoding/json/v2_options.go:50` — `//     It does recursively take effect on Go numbers within a composite Go type.`
- `encoding/json/v2_diff_test.go:354` — ``"Struct":{"Field":` + quoteOnlyV2("1") + `},`, // in v2, numbers are recursively stringified`

## Rejected by local verification

- Merge semantics invert for maps, slices, and arrays
