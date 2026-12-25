# Changelog

## 0.11.3 — 2026-12-25

- Show when an integration has failed to load or is disabled, even if Home
  Assistant has cleared its HTTP client. Previously this could prompt users
  to enable an already supported counter. Preserve history and resume counting
  when the integration recovers. Missing-data notification preferences are unchanged.

## 0.11.2 — 2026-12-11

- Keep missing or stale measurement diagnostics on the dashboard without sending
  notifications by default. Intermittent provider failures no longer create
  repeated messages through persistent-notification forwarding automations.
- Add **Alert delivery → Missing or stale data notifications** to opt in or turn
  these notifications off. Turning them off clears existing missing-data notices
  and persists across restarts and updates.
- Preserve warning, critical and cutoff notifications independently of this setting.
- Distinguish GitHub timeouts and connectivity failures from rejected credentials.

## 0.11.1 — 2026-12-08

- Fix setup failure when slow cloud reporting exceeds Home Assistant's bootstrap
  deadline. Start polling in an entry-owned background task and publish each
  provider independently while local sensors continue updating.
- Isolate unexpected provider failures and retain cancellation on unload.
- Add **Disconnect sensor or manual source** to remove obsolete sources from
  active monitoring, disable their cutoff and retain archived history.
- Update installation instructions following approval into the default HACS catalog.
- Document optional owner-side opt-in patches for Mashov, Life360 and Xiaomi.
  Quota Guard does not install patches or access their private clients.

## 0.11.0 — 2026-11-22

- Address the HACS review by removing all domain-specific/private-client request
  counter paths. Discovery only uses the integration author's explicit
  `runtime_data.quota_guard_sessions` opt-in interface.
- Pause earlier automatic counters without that interface, retain their history,
  and clear current measurements so stale observations cannot trigger cutoff.
- Update setup guidance, examples and counter status messages to explain opt-in
  support. Mashov, Life360 and Xiaomi require upstream support or a usage sensor.

## 0.10.1 — 2026-11-14

- Show supported request counters immediately when their integration starts from
  cached data and has not yet created an HTTP client. Display "Waiting for HTTP
  client" without a fabricated zero, then attach and count automatically.

## 0.10.0 — 2026-11-14

- Automatically discover scoped HTTP request counters for supported Mashov,
  Life360, Xiaomi Cloud Map Extractor and owned-session integrations such as
  Meitav 1.0.2. Persist daily observed counts, handle reloads and label partial days.
- Stop treating unrelated cloud connections and catalog integrations as missing
  quota monitors. Keep actual integration errors distinct from unknown allowances.
- Add grouped AI setup for nine providers, API/team reports and honest manual or
  sensor paths for personal subscriptions. Add dedicated Tuya and IMOU usage forms.
- Allow warning/critical amounts and low-balance thresholds without a quota.
  Keep persistent alerts independent of cutoff; add optional existing HA notify
  destinations for email, Telegram, GreenAPI and other channels, off by default.
- Add explicit provider target validation and optional key/API/spend controls.
  Preserve separate HA cutoff and Oracle SOFTSTOP. Never re-enable automatically.
- Add Microsoft Family Safety and Google Family Link daily screen-time forms.
- Add an idempotent English dashboard view installer, automation blueprint,
  synthetic screenshots and source-backed setup/control documentation.

## 0.9.0 — 2026-11-14

- Add direct Oracle Cloud API setup using an explicitly supplied OCI signing key.
  Select reported service/SKU/unit meters independently of any application or
  external sensor; enter account-specific monthly allowances without guessed limits.
- Make warning and cutoff percentages configurable per source. The same settings
  drive notifications, dashboard markers and automatic-action decisions.
- Add opt-in Oracle compute power-off with explicit instance OCIDs and target
  confirmation. Validate targets before saving; use only SOFTSTOP with an ETag.
  Never start, restart or terminate an instance. Keep monitoring and HA integration
  cutoff separate from Oracle power-off.
- Preserve unknown usage and delayed-report explanations. Reject manual reports
  for API-managed metrics; stale or missing data cannot trigger a shutdown.
- Replace the application-specific Oracle sensor example with a generic example
  and document OCI credentials, permissions, reporting delay and power-off limits.

## 0.8.2 — 2026-11-14

- Default the dashboard to English even when Home Assistant's profile language is
  Hebrew. Keep explicit `language: he` and `language: auto` options.
- Use English default entity labels independently of the system language, preserve
  user-defined source names, and avoid repeating the provider name in usage entities.

## 0.8.1 — 2026-11-14

- Show saved GitHub/Google connections as service devices with a connection-status
  entity, including a pending state before the first poll.
- Add a named usage entity for each active source, including manual sensor sources.
  Keep stale, missing and delayed measurements unavailable instead of reporting zero.
- Discover sources dynamically and remove only Quota Guard's obsolete entities
  when a provider is removed; retain archived quota history.
- Open the README setup guide from Home Assistant's help button. Explain credential
  creation, exact form fields, Google read permissions and post-save verification.
- Add English/Hebrew field help and direct provider-specific README links.

## 0.8.0 — 2026-11-14

- Show actionable diagnostics for missing sensors/attributes, invalid usage or
  limits, missing or timezone-less timestamps, stale/future measurements, wrong
  reporting months, invalid cutoff targets and missing explicit cutoff consent.
- Show retired GitHub/Google/Tuya sources with reconnection instructions and
  retained history, instead of silently removing them from the dashboard.
- Add an administrator-only acknowledgment for retired sources; it cannot hide
  problems in active sources or delete history.
- Separate provider authentication, permission and rate-limit errors from general
  data unavailability. Surface integration setup failures independently of quota coverage.
- Add English/Hebrew explanations and direct settings links. Block cutoff while
  an active metric has a configuration error.
- Use a stable, versioned bootstrap URL so a cached frontend URL continues to
  resolve after an upgrade/restart. Keep fingerprinted URLs for live card upgrades.

## 0.7.0 — 2026-11-14

- Resolve the HACS review: no access to other integrations' GitHub tokens or Google
  service accounts. Optional connections now use Quota Guard's own credential forms.
- Remove the Tuya SDK HTTP observer and all runtime client patching.
- Default every source and the configure action to monitor-only. Only an explicit
  administrator mapping with cutoff enabled can disable an integration. Provider
  polls preserve that choice and cannot infer targets or enable enforcement.
- Migrate legacy automatic metrics to retained history and reset old cutoff flags
  before the first evaluation. Keep sensor sources, history and events; never
  automatically re-enable integrations that were previously disabled.
- Add English/Hebrew provider connection, removal and cutoff mapping screens.

## 0.6.0

- Save configuration and evaluate submitted/sensor measurements without waiting for slow cloud polls; skip overlapping polls.
- Add native Configure options and a dashboard form for adding and editing sensor sources, with English and Hebrew labels.
- Support external services without cutoff targets, reference usage-page links, sensor attributes, separate period/timestamp sensors, and explicitly configured monthly periods.
- Preserve unknown/stale status when measurements are missing and invalidate prior-month samples at a configured monthly reset.
- Recognize IMOU OP1013 setup failures without a repair, keep one notice per account/month, and clear inactive historical incidents when the integration recovers.
- Reject unsafe usage URLs and prevent built-in sources from being overwritten through manual configuration.


## 0.5.2

- Show IMOU monthly call exhaustion in Needs attention, with one closing notice, the expected reset date and a visible pause on further alerts.


## 0.5.1

- Fix upgrades keeping an already registered older dashboard implementation.
- Use content-addressed card URLs and reconcile frontend registration on reload.
- Detect newer backend assets from open cards and show card/monitor versions.
- Build and verify complete release archives; test component replacement preserves quota history and dashboard configuration.


## 0.5.0

- Display measured usage and raw-unit history even when the limit is unknown.
- Passively count official Tuya Sharing SDK HTTP attempts in this HA instance.
- Link mapped cutoff integrations and directly related automations.
- Accept generic usage-only reports and sensors; never derive percentages or cutoffs without a verified limit.

- Clarify that unavailable quota data does not indicate a disconnected integration.
- Explain Google Translate TTS separately from metered Google Cloud TTS.


## 0.4.0

- English-default dashboard, provider descriptions and notifications.
- Hebrew translations, RTL layout, localized dates and numbers.
- Automatic Home Assistant language selection and explicit card language override.
- Reusable dashboard YAML template and stable alert deduplication across language changes.


## 0.3.0 — 2026-10-31

- Distinguish a successful empty Google usage query from a monitoring outage.
  Show the numeric count of reported requests (zero) with its reporting period
  and check time, without treating it as a verified zero-use quota sample.
- Stop false missing-data notifications for fresh, successful empty reports.
  Never enforce cutoff or add a zero history point from an empty response.
- Persist the missing-data notification latch. Unchanged alerts are not recreated
  every minute or after restart, preventing repeated forwarded Telegram messages.
- Add source-linked reference cards for Telegram Bot, Tuya and Xiaomi MIoT.
  Keep per-endpoint, per-chat, per-group and connection-mode scope explicit.
- Identify Tuya Sharing SDK separately from Developer Cloud OpenAPI quotas;
  distinguish Xiaomi Auto, Local and Cloud connection modes.
- Correct Telegram photo/file limits and document standard-server exceptions.
- Reject missing or invalid numeric provider points rather than converting them
  into zero; scope Google quota queries to the consumer quota resource.

## 0.2.0 — 2026-10-31

First public HACS release of Cloud Quota Guard.

- Bundled dashboard with clickable service tiles, usage history, search and filters.
- Separate unknown limits, missing measurements, stale readings and fresh data.
- GitHub REST core and supported Google project quota adapters.
- Administrator-only sensor configuration and measurement reporting actions.
- Persistent warnings at 90% and mapped integration cutoff at 95%.
- Source timestamp validation, reset-aware history, and recovery notification cleanup.
- Local Home Assistant brand icons, English/Hebrew setup and action descriptions.

The integration domain remains `quota_guard` for compatibility with existing installations.
