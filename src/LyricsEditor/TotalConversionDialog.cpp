#include "TotalConversionDialog.h"

TotalConversionDialog::TotalConversionDialog()
{
	Title("Total Conversion - Lyrics Editor").Sizeable().Zoomable();
	SetRect(0, 0, 500, 350);

	Label* lbl = new Label();
	lbl->SetLabel("Explain what you want to change (style, mood, theme, etc.):");
	Add(lbl->LeftPos(8, 400).TopPos(8, 20));

	Add(edit_instructions_.HSizePos(8, 8).VSizePos(32, 48));

	Add(btn_copy_task_.RightPos(136, 180).BottomPos(8, 30));
	btn_copy_task_.SetLabel("Copy Task to Clipboard");
	btn_copy_task_.WhenAction = THISBACK(OnCopyTask);

	Add(btn_cancel_.RightPos(8, 120).BottomPos(8, 30));
	btn_cancel_.SetLabel("Cancel");
	btn_cancel_.WhenAction = [=] { Break(IDCANCEL); };
}

void TotalConversionDialog::OnCopyTask()
{
	Break(IDOK);
}

// ---------------------------------------------------------------------------
// TotalConversionCompareDialog

TotalConversionCompareDialog::TotalConversionCompareDialog(const SongModel& old_song, const RuleSet& rules)
	: old_song_(old_song), rules_(rules)
{
	Title("Compare Conversion Alternatives - Lyrics Editor").Sizeable().Zoomable();
	SetRect(0, 0, 1000, 650);

	Add(grid_compare_.HSizePos(8, 8).VSizePos(8, 170));
	grid_compare_.WhenLeftClick = THISBACK(OnGridClick);
	grid_compare_.WhenLeftDouble = THISBACK(OnGridDoubleLeft);
	grid_compare_.WhenBar = THISBACK(OnGridMenu);

	Label* lbl = new Label();
	lbl->SetLabel("Explanation for rewrite / iteration:");
	Add(lbl->LeftPos(8, 400).BottomPos(136, 20));

	Add(edit_iteration_.HSizePos(8, 8).BottomPos(44, 90));

	Add(btn_copy_feedback_.LeftPos(8, 200).BottomPos(8, 30));
	btn_copy_feedback_.SetLabel("Copy Feedback to Clipboard");
	btn_copy_feedback_.WhenAction = THISBACK(OnCopyFeedback);

	Add(btn_paste_new_.LeftPos(216, 180).BottomPos(8, 30));
	btn_paste_new_.SetLabel("Paste New Alternatives");
	btn_paste_new_.WhenAction = THISBACK(OnPasteNew);

	Add(btn_accept_all_.RightPos(472, 120).BottomPos(8, 30));
	btn_accept_all_.SetLabel("Accept All");
	btn_accept_all_.WhenAction = THISBACK(OnAcceptAll);

	Add(btn_reject_all_.RightPos(284, 180).BottomPos(8, 30));
	btn_reject_all_.SetLabel("Keep Original (Reject All)");
	btn_reject_all_.WhenAction = THISBACK(OnRejectAll);

	Add(btn_apply_.RightPos(136, 140).BottomPos(8, 30));
	btn_apply_.SetLabel("Apply & Close");
	btn_apply_.WhenAction = THISBACK(OnApply);

	Add(btn_cancel_.RightPos(8, 120).BottomPos(8, 30));
	btn_cancel_.SetLabel("Cancel");
	btn_cancel_.WhenAction = THISBACK(OnCancel);
}

bool TotalConversionCompareDialog::LoadAlternatives(const String& toon_text)
{
	response_.alternatives.Clear();
	bool loaded = false;
	if (LoadFromTOON(response_, toon_text)) {
		loaded = true;
	} else if (LoadFromJson(response_, toon_text)) {
		loaded = true;
	}

	if (!loaded || response_.alternatives.IsEmpty()) {
		return false;
	}

	int alt_count = response_.alternatives.GetCount();
	int line_count = old_song_.lines.GetCount();

	selected_alt_idx_.SetCount(line_count);
	for (int i = 0; i < line_count; i++) {
		selected_alt_idx_[i] = 0; // Default to Alternative 1
	}

	grid_compare_.Reset();
	grid_compare_.ColumnSortThreeState();
	grid_compare_.AddColumn("Line #", 12).Sorting();
	grid_compare_.AddColumn("Old Lyrics", 45).Sorting();
	grid_compare_.AddColumn("Current Selected", 45).Sorting();

	for (int j = 0; j < alt_count; j++) {
		grid_compare_.AddColumn(response_.alternatives[j].name, 40).Sorting();
	}

	// Bind header clicks to select alternative for all rows
	for (int j = 0; j < alt_count; j++) {
		grid_compare_.HeaderObject().Tab(3 + j).WhenLeftClick = [=] {
			for (int r = 0; r < old_song_.lines.GetCount(); r++) {
				selected_alt_idx_[r] = j;
			}
			SyncGrid();
		};
	}

	// Bind Old Lyrics header click to restore original for all rows
	grid_compare_.HeaderObject().Tab(1).WhenLeftClick = [=] {
		for (int r = 0; r < old_song_.lines.GetCount(); r++) {
			selected_alt_idx_[r] = -1;
		}
		SyncGrid();
	};

	SyncGrid();
	return true;
}

void TotalConversionCompareDialog::SyncGrid()
{
	int sel = grid_compare_.GetCursor();
	int scroll = grid_compare_.GetScroll();
	grid_compare_.Clear();

	int line_count = old_song_.lines.GetCount();
	int alt_count = response_.alternatives.GetCount();

	for (int i = 0; i < line_count; i++) {
		const LyricsLine& line = old_song_.lines[i];
		
		int sel_alt = selected_alt_idx_[i];
		String selected_text = line.text;
		if (sel_alt >= 0 && sel_alt < alt_count) {
			if (i < response_.alternatives[sel_alt].lines.GetCount()) {
				selected_text = response_.alternatives[sel_alt].lines[i].text;
			}
		}

		Color sel_bg = (sel_alt == -1) ? Color(240, 240, 240) : Color(220, 255, 220);
		Color sel_fg = (sel_alt == -1) ? Color(100, 100, 100) : Color(0, 128, 0);

		Vector<Value> row_data;
		row_data.Add(Format("%d", i + 1));
		row_data.Add(AttrText(line.text).NormalPaper(Color(255, 255, 255)));
		row_data.Add(AttrText(selected_text).NormalPaper(sel_bg).NormalInk(sel_fg).Bold());

		for (int j = 0; j < alt_count; j++) {
			String alt_text = "";
			if (i < response_.alternatives[j].lines.GetCount()) {
				alt_text = response_.alternatives[j].lines[i].text;
			}

			bool selected = (sel_alt == j);
			Color bg = selected ? Color(220, 255, 220) : Color(255, 255, 255);
			Color fg = selected ? Color(0, 128, 0) : Color(30, 30, 30);
			row_data.Add(AttrText(alt_text).NormalPaper(bg).NormalInk(fg));
		}

		grid_compare_.Add(row_data);
	}

	if (sel >= 0 && sel < grid_compare_.GetCount()) {
		grid_compare_.SetCursor(sel);
	}
	grid_compare_.ScrollTo(scroll);
}

void TotalConversionCompareDialog::OnGridClick()
{
	int col = grid_compare_.GetClickColumn();
	int row = grid_compare_.GetCursor();
	int alt_count = response_.alternatives.GetCount();

	if (row >= 0 && row < old_song_.lines.GetCount()) {
		if (col == 1) {
			selected_alt_idx_[row] = -1;
			SyncGrid();
		} else {
			int alt_idx = col - 3;
			if (alt_idx >= 0 && alt_idx < alt_count) {
				selected_alt_idx_[row] = alt_idx;
				SyncGrid();
			}
		}
	}
}

void TotalConversionCompareDialog::OnCopyFeedback()
{
	String instructions = (~edit_iteration_).ToString();
	if (instructions.IsEmpty()) {
		PromptOK("Ole hyvä ja kirjoita selite ensin.");
		return;
	}

	String task;
	task << "Task: Total conversion iteration of the song '" << old_song_.title << "'.\n\n";
	task << "## Iteration Goal\n";
	task << instructions << "\n\n";
	task << "Please correct the song based on the original song and rules, and provide 1 to 5 updated alternatives matching the target schema.\n\n";
	task << "## Target JSON Schema\n";
	task << "```json\n";
	task << "{\n";
	task << "  \"alternatives\": [\n";
	task << "    {\n";
	task << "      \"name\": \"Alternative 1: <Short description>\",\n";
	task << "      \"lines\": [\n";
	task << "        { \"text\": \"Rewritten line text\" }\n";
	grid_compare_.Get(0, 0); // dummy usage to keep compiler happy
	task << "      ]\n";
	task << "    }\n";
	task << "  ]\n";
	task << "}\n";
	task << "```\n\n";

	WriteClipboardText(task);
	PromptOK("Iteraatioprompt kopioitu leikepöydälle!");
}

void TotalConversionCompareDialog::OnPasteNew()
{
	String clip = ReadClipboardText();
	if (clip.IsEmpty()) {
		PromptOK("Leikepöytä on tyhjä.");
		return;
	}

	String json_text = clip;
	int start = clip.Find("```json");
	if (start >= 0) {
		start += 7;
		int end = clip.Find("```", start);
		if (end >= 0) {
			json_text = clip.Mid(start, end - start);
		}
	} else {
		start = clip.Find("{");
		if (start >= 0) {
			int end = clip.ReverseFind("}");
			if (end >= start) {
				json_text = clip.Mid(start, end - start + 1);
			}
		}
	}

	if (LoadAlternatives(json_text)) {
		PromptOK("Uudet vaihtoehdot ladattu onnistuneesti!");
	} else {
		PromptOK("Vaihtoehtojen lataus epäonnistui. Varmista validi JSON.");
	}
}

void TotalConversionCompareDialog::OnApply()
{
	Break(IDOK);
}

void TotalConversionCompareDialog::OnCancel()
{
	Break(IDCANCEL);
}

void TotalConversionCompareDialog::OnRejectAll()
{
	for (int r = 0; r < old_song_.lines.GetCount(); r++) {
		selected_alt_idx_[r] = -1;
	}
	SyncGrid();
}

void TotalConversionCompareDialog::OnAcceptAll()
{
	for (int r = 0; r < old_song_.lines.GetCount(); r++) {
		selected_alt_idx_[r] = 0;
	}
	SyncGrid();
}

void TotalConversionCompareDialog::OnGridDoubleLeft()
{
	int row = grid_compare_.GetCursor();
	if (row >= 0 && row < old_song_.lines.GetCount()) {
		if (selected_alt_idx_[row] >= 0) {
			selected_alt_idx_[row] = -1;
		} else {
			selected_alt_idx_[row] = 0;
		}
		SyncGrid();
	}
}

void TotalConversionCompareDialog::OnGridMenu(Bar& bar)
{
	int row = grid_compare_.GetCursor();
	if (row < 0 || row >= old_song_.lines.GetCount()) return;

	bar.Add("Use Original Line (Keep)", [=] {
		selected_alt_idx_[row] = -1;
		SyncGrid();
	});

	int alt_count = response_.alternatives.GetCount();
	for (int j = 0; j < alt_count; j++) {
		bar.Add("Use " + response_.alternatives[j].name, [=] {
			selected_alt_idx_[row] = j;
			SyncGrid();
		});
	}
}

SongModel TotalConversionCompareDialog::GetResultSong() const
{
	SongModel res = old_song_;
	int alt_count = response_.alternatives.GetCount();
	for (int i = 0; i < res.lines.GetCount(); i++) {
		int alt = selected_alt_idx_[i];
		if (alt >= 0 && alt < alt_count) {
			if (i < response_.alternatives[alt].lines.GetCount()) {
				res.lines[i].text = response_.alternatives[alt].lines[i].text;
			}
		}
	}
	return res;
}
