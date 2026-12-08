# Optional integration-owned request-counter interfaces

Quota Guard automatically observes only sessions explicitly offered by
`entry.runtime_data.quota_guard_sessions`. It does not install these patches,
inspect another integration's private clients, or read its credentials.

## Maintained releases (recommended)

These releases include the interface in the integration itself, so updates from
the same repository retain support. No local patch is needed.

| Integration | Release | Update repository |
| --- | --- | --- |
| Mashov | [v1.8.1](https://github.com/NirBY/ha-mashov/releases/tag/v1.8.1) | `NirBY/ha-mashov` |
| Life360 | [0.11.1](https://github.com/NirBY/ha-life360/releases/tag/0.11.1) | `NirBY/ha-life360` |
| Xiaomi Cloud Map Extractor | [v3.0.0-alpha-25](https://github.com/NirBY/Home-Assistant-custom-components-Xiaomi-Cloud-Map-Extractor/releases/tag/v3.0.0-alpha-25) (prerelease) | `NirBY/Home-Assistant-custom-components-Xiaomi-Cloud-Map-Extractor` |

Life360 and Xiaomi are maintained forks. Their upstream proposals are
[Life360 #112](https://github.com/pnbruckner/ha-life360/pull/112) and
[Xiaomi #804](https://github.com/PiotrMachowski/Home-Assistant-custom-components-Xiaomi-Cloud-Map-Extractor/pull/804);
upstream support is pending. Configure Marketplace/HACS to follow the repository
in this table, and enable prereleases for Xiaomi. Do not install two repositories
over the same integration domain. Merely copying code while keeping the old
update source is not a durable migration. Keep existing integration entries and
credentials when switching the update source; back up before migration.

## Historical local patches

The patches below were prepared before maintained releases were available.
They are administrator-applied local extensions, **not upstream support claims**:

| Patch | Prepared against | Ownership boundary |
| --- | --- | --- |
| `mashov-opt-in.patch` | Mashov 1.8.0 | The client offers its own session; its coordinator becomes runtime data. |
| `life360-opt-in.patch` | Life360 0.11.0 | The account coordinator offers its own active sessions through runtime data. |
| `xiaomi_cloud_map_extractor-opt-in.patch` | Xiaomi Cloud Map Extractor v3.0.0-alpha-24 | The entry records sessions created by its own factory in a weak set. |
| `meitav-owned-session.patch` | Meitav Tariff Sync 1.0.2 | The integration owns and offers its HTTP session. Newer versions may already include it. |

Back up the affected integration and verify the patch against its exact version
before applying. Restart Home Assistant after source changes. An update of that
integration may replace a local patch; the lasting solution is to incorporate the
interface into its maintained release. Quota Guard never silently reapplies patches.
If opt-in disappears, the counter pauses and retains history instead of inventing
usage or triggering cutoff from an old reading.

Only requests observed after attachment are counted. Cached startup can show
**Waiting for an opted-in HTTP client** until the integration creates its session.
These counts cover this Home Assistant instance, not an account-wide allowance.
No provider quota is inferred, and automatic cutoff remains off by default.
