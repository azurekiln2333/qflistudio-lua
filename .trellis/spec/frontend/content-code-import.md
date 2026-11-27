# Content Lists and Code Import

## 1. Scope and Trigger

Offline content UI lives in sibling checkout `../qflistudio-core` (Dart package `qfli_studio_core`). Changes span
`local_content_pages.dart`, `code_snippet.dart`, project storage, entry lookup,
and editor session restoration. Apply these contracts when changing tutorial
lists, example details, or snippet import actions.

## 2. Signatures

```dart
typedef CodeImportResult = ({Project project, String path});

CodeImportService.openInEditor({
  required ExampleCode example,
  required String fileName,
  String? location,
});
CodeImportService.importIntoProject({
  required Project project,
  required ExampleCode example,
  required String fileName,
  bool overwrite = false,
});
ProjectStore.createProjectFromExample({
  required String name,
  required ExampleCode example,
  String? location,
  String? fileName,
});
ProjectConfig.write({
  required String projectRoot,
  required String name,
  required String language,
  String type = '',
  String? entryFile,
  bool strict = false,
});
```

## 3. Contracts

- Outer pages are MD3 lists of bundled titles and summaries. Code actions and
  source text belong to details. Keep existing navigation.
- `CodeSnippet` uses the current controller text for editable examples.
- Import-to-editor creates an app-owned persistent working directory under
  `code_snippets`. The service itself does not register it; the dialog calls
  `ProjectStore.addExisting` so users can reopen it from the home list. The
  user explicitly confirmed this registration behavior.
- Import-to-project chooses a new project or an existing local project. Cloud
  and missing directories are unavailable destinations.
- Filenames are basenames, not paths. Place them in the target template's
  main-file folder. Unknown snippet types retain their actual metadata.
- A new project writes the selected snippet before registration, removes the
  generated default entry, and records relative `entryFile` in
  `.qfli/project.json`. Existing-project imports retain existing entry metadata.
- `RunnerService.findEntry` prefers an existing configured entry within the
  resolved project root. Absolute, escaping, missing, or invalid entries fall
  back to legacy profile/default entry names.
- Both UI import paths push `EditorPage(initialOpenPath: result.path)`.
  Restore old tabs first, then select the explicit path before the saved active
  tab. Keep the remaining restored files.
- Replacement requires explicit confirmation. Prepare and flush a temporary
  file beside the destination, check `FileBackup.backupBeforeOverwrite`, and
  rename only after preparation succeeds. Clean only the import's temporary
  resources. Failed registration removes its tentative memory entry inside
  the persistence queue before the next write reads current state.
- Registry persistence prepares and flushes a unique temporary file in the
  registry's parent directory, then renames it over the destination. A denied
  write or replacement must preserve the previous registry bytes. Cleanup
  deletes only this operation's file and its nonrecursive temporary directory.
- Local registrations remain pending until their own replacement succeeds.
  Other queued saves exclude them; the registration's own save may include
  only its pending project. Clear pending state inside the queue on success
  or rollback, and notify listeners after a failed registration.
- Refresh waits for the latest write-queue tail to settle before reading.
  A new registration queued while refresh awaits an earlier save must also
  finish before refresh can replace memory with the disk snapshot. Preserve
  the existing revision guard for mutations during the disk read.

## 4. Validation and Errors

| Condition | Result |
| --- | --- |
| Empty/path/control/reserved filename, trailing dot or whitespace, over 255 characters | `invalidFileName` |
| Occupied file without replacement confirmation, directory or link target | `fileExists`; preserve target |
| Cloud/missing project, resolved destination outside project root | `projectUnavailable` |
| Missing app-owned storage | `storageUnavailable` |
| Write, preparation, or backup failure | `FileSystemException`; show localized error and allow retry |
| Local registry write/replacement failure | `ProjectResult(error: ..., project: null)`; preserve old registry, remove tentative project, notify and recover queue |
| Cancel dialog or reject replacement | Stay in details/import form; preserve original |

## 5. Cases

- Good: edited Lua code imported as `lesson-42.lua`, selected immediately and
  accessible again from the home list.
- Base: default filename retained, template companions preserved, new entry
  recorded and runnable.
- Bad: `../escape.lua` is rejected before writing. An existing `entry.lua`
  remains unchanged when replacement is cancelled or backup preparation fails.

## 6. Required Verification

Run all test, screenshot-generation and analysis commands only in GitHub Actions. Root `AGENTS.md` overrides historical local instructions. Keep the pinned shared-core checkout separate from this repository.

- `test/code_import_service_test.dart`: real file contents, custom entry
  execution, exclusive-name races, stale entry fallback, replacement backup,
  backup failure, registry rollback, refresh, and retry. On Windows, hold a
  real registry file with `FileLock.exclusive` and assert its bytes remain
  unchanged after failed registration and its temporary resources are removed.
  Force an earlier successful save followed by a failed registration: neither
  JSON nor the last published listener state may contain the failed project.
  Hold a queued save during refresh and assert refresh waits for registrations
  added while it was waiting.
- `test/content_import_workflow_test.dart`: real bundled lists, both detail
  actions, edited contents, custom names, new/existing navigation, restored
  tabs, invalid names, cancellation, replacement and write errors.
- Shared core content tests cover HomePage routing, saved examples, and large
  text. Keep `studio_profile_test.dart` free of outer-page source previews.
- Inspect narrow/wide captures generated by
  `flutter test test/content_import_workflow_test.dart --dart-define=CONTENT_SCREENSHOTS=true`.
- Initialize cached storage, activity services, and bundled content outside
  widget-test fake time. Async operations created in an earlier test's fake
  zone can leave later tests waiting indefinitely. Pump after real I/O; do not
  use `pumpAndSettle` while an import waits for a replacement decision.
- Reinstall mocked asset channels in each test's `setUp`; preload bundled
  content after evicting its cache and before entering widget fake time.
- Wait for layout after scrolling and for exit animations after navigation.
  A floating snackbar can cover footer buttons; dismiss it before the next
  action. Assert hit-testability so a missed click cannot become a write timeout.
- Windows may report `PathAccessException`, a `FileSystemException` subclass.
  Check exception types in service tests and the failing path in UI errors,
  rather than requiring the literal base-class name in an error message.

## 7. Wrong and Correct

Wrong: register a generated template before overwriting its default entry, then
open the editor without selecting the imported file. Failed writes can appear
successful and restored history can hide the new source.

Correct: write the selected source and entry metadata, register only after
successful writes, navigate with the absolute imported path, and apply that
explicit selection after restoring the other tabs.

Wrong: directly overwrite `projects.json` or let any queued save serialize
every tentative registration. A failed write can erase the old registry or
leave a failed project on disk and restore it during refresh.

Correct: flush prepared JSON and replace only after preparation succeeds;
include pending registrations only in their own writes, clear them inside the
queue, and refresh only after the latest queue tail settles.
