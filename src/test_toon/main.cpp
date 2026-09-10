#include <Core/Core.h>

using namespace Upp;

struct AltLine : Moveable<AltLine> {
	String text;

	void Jsonize(JsonIO& json) {
		json("text", text);
	}
};

struct ConversionAlternative : Moveable<ConversionAlternative> {
	String name;
	Vector<AltLine> lines;

	void Jsonize(JsonIO& json) {
		json
			("name", name)
			("lines", lines)
		;
	}
};

struct TotalConversionResponse {
	Vector<ConversionAlternative> alternatives;

	void Jsonize(JsonIO& json) {
		json("alternatives", alternatives);
	}
};

void TestParse(const String& toon, const char* label)
{
	Value val = ParseTOON(toon, false);
	if (val.IsError()) {
		LOG(label << " - Error: " << GetErrorText(val));
	} else {
		LOG(label << " - Success!");
		TotalConversionResponse resp;
		if (LoadFromTOON(resp, toon)) {
			LOG("  Loaded successfully! Alt count: " << resp.alternatives.GetCount());
			if (resp.alternatives.GetCount() > 0) {
				LOG("  Alt 1 lines: " << resp.alternatives[0].lines.GetCount());
				if (resp.alternatives[0].lines.GetCount() > 0) {
					LOG("  First line: " << resp.alternatives[0].lines[0].text);
				}
			}
		} else {
			LOG("  LoadFromTOON failed.");
		}
	}
}

CONSOLE_APP_MAIN
{
	StdLogSetup(LOG_COUT);

	// Test 1: Tabular array with double quotes around values containing commas
	String toon1 = 
		"alternatives[2]:\n"
		"  - name: Alternative 1\n"
		"    lines[2]{text}:\n"
		"      \"I roll in late, case latch still cold\"\n"
		"      \"Your wrist stamp smears where my coffee goes cold\"\n"
		"  - name: Alternative 2\n"
		"    lines[2]{text}:\n"
		"      \"I roll in late, case latch still cold\"\n"
		"      \"Your collar hangs loose, my coffee goes cold\"\n";
	TestParse(toon1, "Test 1 (Tabular with quotes)");

	// Test 2: List of objects (standard list format)
	String toon2 = 
		"alternatives[2]:\n"
		"  - name: Alternative 1\n"
		"    lines[2]:\n"
		"      - text: I roll in late, case latch still cold\n"
		"      - text: Your wrist stamp smears where my coffee goes cold\n"
		"  - name: Alternative 2\n"
		"    lines[2]:\n"
		"      - text: I roll in late, case latch still cold\n"
		"      - text: Your collar hangs loose, my coffee goes cold\n";
	TestParse(toon2, "Test 2 (List of objects)");

	// Test 3: List of objects with quotes
	String toon3 = 
		"alternatives[2]:\n"
		"  - name: Alternative 1\n"
		"    lines[2]:\n"
		"      - text: \"I roll in late, case latch still cold\"\n"
		"      - text: \"Your wrist stamp smears where my coffee goes cold\"\n"
		"  - name: Alternative 2\n"
		"    lines[2]:\n"
		"      - text: \"I roll in late, case latch still cold\"\n"
		"      - text: \"Your collar hangs loose, my coffee goes cold\"\n";
	TestParse(toon3, "Test 3 (List of objects with quotes)");
}
