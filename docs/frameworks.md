# JUnit reporter compatibility

SuiteLedger reads the XML a reporter writes. Two runners for the same framework can produce different identities or skip markers. The following checks used the parser on main after f71f0c3. The GoogleTest fixes are pending release. Counts below give all distinct identities followed by the number skipped.

| Framework and reporter | Status | Evidence and boundary |
| --- | --- | --- |
| pytest 9.2.0, `--junitxml` | Verified | Live runner and CLI across Linux, Windows and macOS in the [pilot](https://github.com/winzysss/suiteledger/actions/runs/47096261482). A [separate fixture](https://raw.githubusercontent.com/dorny/test-reporter/a49bbc60f4a8d81cf3800a2307b345f7b841c22a/__tests__/fixtures/python-xunit-pytest.xml) yielded 10 / 2. |
| Python unittest with XML reporter | Experimental | A [third-party captured report](https://raw.githubusercontent.com/dorny/test-reporter/a49bbc60f4a8d81cf3800a2307b345f7b841c22a/__tests__/fixtures/python-xunit-unittest.xml) yielded 8 / 2. Reporter version unknown. |
| Jest 30.5.2 with jest-junit 17.0.0 | Compatible with limitations | A generated sample yielded 2 / 1. A [larger real report](https://raw.githubusercontent.com/dorny/test-reporter/a49bbc60f4a8d81cf3800a2307b345f7b841c22a/__tests__/fixtures/external/jest/jest-test-results.xml) has duplicate identities and the check stops. |
| Vitest 5.1.2 JUnit | Verified | Built-in JUnit reporter, generated on Windows, 2 / 1. |
| Playwright Test 1.65.2 JUnit | Verified | Two runner assertions on Windows, 2 / 1. Browser execution and retries were outside this probe. Use a separate environment per Playwright project if identities overlap. |
| Mocha 12.0.3 xunit | Verified | Built-in `xunit`, 2 / 1. The separate mocha-junit-reporter 2.2.1 failed during reporter construction with this Mocha version. |
| Maven Surefire | Experimental | An [upstream report](https://github.com/apache/maven-surefire/blob/f5560edb4e3be1e4997cf4c12d0041f49ec32471/maven-surefire-report-plugin/src/test/resources/surefire-1894/TEST-surefire.MyTest.xml) yielded 1 / 0. Rerun extensions were outside the sample. |
| Gradle test results | Experimental | An [archived test report](https://github.com/MarkWolters/gatling-dse-mwsims/blob/81eed42c240aa63214418525fd966a55f9e9b78a/build/test-results/test/TEST-sims.OrdersSimulationsSpec.xml) yielded 3 / 3. This probe reads the saved result from a Gradle project. |
| JUnit 4 XML | Experimental | A [captured Java report](https://raw.githubusercontent.com/dorny/test-reporter/a49bbc60f4a8d81cf3800a2307b345f7b841c22a/__tests__/fixtures/external/java/junit4-basic.xml) yielded 6 / 0. JUnit Platform native Open Test Reporting is a different schema. |
| NUnit native output | Unsupported | This [NUnit XML fixture](https://raw.githubusercontent.com/dorny/test-reporter/a49bbc60f4a8d81cf3800a2307b345f7b841c22a/__tests__/fixtures/dotnet-nunit.xml) is rejected at the root. Third-party JUnit exporter compatibility is **Not tested**. |
| xUnit.net native XML and TRX | Unsupported | Native XML uses an `assemblies` root. An [xUnit v3 TRX fixture](https://raw.githubusercontent.com/dorny/test-reporter/a49bbc60f4a8d81cf3800a2307b345f7b841c22a/__tests__/fixtures/dotnet-xunitv3.trx) was rejected at the root. Third-party JUnit exporters are **Not tested**. [Native schema](https://xunit.net/docs/format-xml-v2) |
| GoogleTest XML | Compatible with limitations | Named disabled and failed-then-skipped cases have regression tests. The complete [upstream golden report](https://github.com/google/googletest/blob/be8e93c4af1a74234d7d3e3bc2ff0bfa99443bd5/googletest/test/gtest_xml_output_unittest.py) also includes an unnamed ad-hoc case. SuiteLedger rejects the report because it cannot track that identity. |
| Catch2 v2.13.10 `-r junit` | Verified | Compiled two passing cases on Windows. The generated report yielded 2 / 0. A newer [approved text template](https://github.com/catchorg/Catch2/blob/35d98071b9871d8be82c136e7e4f223be5261ffc/tests/SelfTest/Baselines/junit.sw.approved.txt) contains placeholders and cannot establish v3 support. |
| Rust cargo-nextest JUnit | Experimental | The [upstream fixture](https://github.com/nextest-rs/nextest/blob/30a5ce373356175646a5a8cdb6975c882616d9ba/fixtures/fixture-project-junit.xml) yielded 3 / 0. Retry outcomes within a testcase have no independent identity. |

[Recorded case names and skip outcomes](../research/results/reporter-probes.json) are available for the four JavaScript runners, the compiled Catch2 sample and the archived Gradle report.

## Repeat the two-test reporter check

Create a passing test named `writes` and a skipped test named `reads` in the framework under evaluation. Generate just that file's results in a fresh directory. For example, with Vitest installed in a project:

```js
import { test, expect } from 'vitest'
test('writes', () => expect(1).toBe(1))
test.skip('reads', () => {})
```

```sh
npx vitest run probe.test.js --reporter=junit --outputFile=junit.xml
```

Other reporter choices used here were Jest `--runInBand --reporters=jest-junit`, Playwright `--reporter=junit` (set `PLAYWRIGHT_JUNIT_OUTPUT_NAME` to a file), and Mocha `--reporter xunit --reporter-option output=junit.xml`. Put the XML under `junit/junit-local-1/`, run `suiteledger init --report-root junit` and inspect the two baseline entries and their `skipped` booleans. Test your actual retry, project and parameter settings before enabling enforcement. [CI integration](ci.md)
