# Architecture Diagrams

This directory contains draw.io diagrams documenting the realtime-callcenterv2 architecture and flows.

## Available Diagrams

### 1. Phone Call Flow (`phone-call-flow.drawio`)
**Complete phone call architecture showing the three phases:**
- Phase 1: Call Setup (EventGrid → `/acs/incoming-call`)
- Phase 2: Call Lifecycle Events (CloudEvents → `/acs/call-events`)
- Phase 3: Audio Streaming (WebSocket → `/realtime-acs`)

**Key highlights:**
- Shows all three separate endpoints
- Demonstrates HTTP vs WebSocket flows
- Includes transcript broadcasting to UI
- Configuration details for callback URLs

### 2. EventGrid vs CloudEvents (`eventgrid-vs-cloudevents.drawio`)
**Side-by-side comparison of the two event types:**
- EventGrid Events (initial notifications)
- CloudEvents (call lifecycle tracking)

**Comparison includes:**
- Purpose and use cases
- Endpoint configuration
- Event format differences
- Code examples
- Frequency (once vs multiple)

### 3. Agent Handover Flow (`agent-handover-flow.drawio`)
**Complete warm transfer workflow with silent observer mode:**
- Step 1: Normal AI call
- Step 2: Customer requests agent
- Step 3: Tool execution (human_handover.py)
- Step 4: Three-way call (silent observer)
- Step 5: Agent speech capture
- Step 6: Call cleanup

**Key features:**
- Warm transfer implementation
- Silent observer mode explanation
- Speech recognition for agent transcripts
- State management and cleanup

## How to Use These Diagrams

### Option 1: Open in draw.io Desktop/Web
1. Go to https://app.diagrams.net/
2. Click "File" → "Open from" → "Device"
3. Select any `.drawio` file from this directory
4. Edit and save as needed

### Option 2: Open in VS Code
1. Install the "Draw.io Integration" extension
2. Open any `.drawio` file directly in VS Code
3. Edit inline with full draw.io functionality

### Option 3: Export to Images
In draw.io:
1. Open the diagram
2. Click "File" → "Export as" → PNG/SVG/PDF
3. Use exported images in documentation

## Diagram Guidelines

When updating diagrams:
- Use consistent color scheme:
  - 🟦 Blue (`#dae8fc`) - Main components/CloudEvents
  - 🟩 Green (`#d5e8d4`) - ACS/Backend components
  - 🟪 Purple (`#e1d5e7`) - EventGrid/Middleware
  - 🟨 Yellow (`#fff2cc`) - Important notes/warnings
  - 🟥 Red (`#f8cecc`) - OpenAI/Critical components
  - ⬜ Gray (`#f5f5f5`) - Supporting information

- Use clear labels and annotations
- Include code snippets where helpful
- Add summary boxes for key takeaways
- Keep text readable (minimum 10pt font)

## Updating Diagrams

When code changes:
1. Update the affected diagram(s)
2. Export new PNG versions if used in README
3. Update this index if new diagrams added
4. Commit both .drawio and exported images

## Related Documentation

- `../KNOWLEDGE_TRANSFER.md` - Complete knowledge transfer guide
- `../REFACTORING_SUMMARY.md` - Code refactoring documentation
- `../REGRESSION_VALIDATION.md` - Validation report
- `../README.md` - Project overview

---

**Last Updated:** October 18, 2025
**Diagrams Created:** 3
**Format:** draw.io XML
