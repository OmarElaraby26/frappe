frappe.ui.form.ControlTableMultiSelectWebForm = class ControlTableMultiSelectWebForm extends frappe.ui.form.ControlTableMultiSelect {
	static horizontal = false;

	make() {
		super.make();
		// Skip client-side link validation — values are pre-approved via server allowlist
		this.df.ignore_link_validation = true;
	}

	// Use pre-fetched df.fields instead of frappe.get_meta (not loaded in web forms)
	get_link_field() {
		if (!this._link_field) {
			this._link_field = (this.df.fields || []).find((f) => f.fieldtype === "Link");
			if (!this._link_field) {
				this._link_field = { fieldname: "value", options: null };
			}
		}
		return this._link_field;
	}

	// Replace ControlLink's server query with static pre-fetched link_options.
	// get_link_options() returns one of three formats depending on doctype config:
	//   - newline-separated string of plain names (no title field, no translation)
	//   - JSON-encoded string of {value, label} objects (title field + translation)
	//   - array of {value, label} objects (title field without translation)
	// Normalise all three to the {value, label} object array that ControlLink's
	// awesomplete-select handler expects (it does get_item(o.text.value).value).
	on_input() {
		let options = this.df.link_options || [];
		if (typeof options === "string") {
			try {
				options = JSON.parse(options);
			} catch {
				// plain newline-separated names → convert to {value, label}
				options = options
					.split("\n")
					.filter(Boolean)
					.map((v) => ({ value: v, label: v }));
			}
		}
		this.awesomplete.list = options;
	}

	// _update_rows keeps this.rows and this._rows_list in sync but not this.doc[fieldname].
	// The remove handler calls _update_rows then async refresh() → refresh_input() reads
	// this.doc[fieldname]. Without this override, that read returns the stale value and
	// the removed pill reappears after refresh.
	_update_rows(rows) {
		super._update_rows(rows);
		if (this.doc) {
			this.doc[this.df.fieldname] = rows;
		}
	}

	// data.js.get_value() calls get_input_value() which returns $input.val() = "".
	// web_form.save() collects values via get_values() → Object.assign(this.doc, doc_values),
	// which overwrites the rows stored by set_model_value with "". The rows never reach
	// the server. Return _get_rows() (reads this.doc[fieldname]) instead.
	get_value() {
		return this._get_rows();
	}

	// Remove btn-link-to-form — navigating to desk has no meaning in web form context
	get_pill_html(value) {
		const encoded_value = encodeURIComponent(value);
		return `
			<button class="data-pill btn tb-selected-value" data-value="${encoded_value}">
				<span class="pill-value">${frappe.utils.escape_html(value)}</span>
				<span class="btn-remove">${frappe.utils.icon("close")}</span>
			</button>
		`;
	}
};
