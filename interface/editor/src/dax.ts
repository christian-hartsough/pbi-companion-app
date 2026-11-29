// Step 3: the DAX language for Monaco, as a classic script (window.Dax).
// - Syntax colors from a Monarch tokenizer: comments, strings, 'Table' names, [Column] and [Measure] references,
//   function calls, keywords and numbers.
// - Autocomplete from the model's own names, which Python reads from the live model and sends to the page:
//   after '  -> tables;            after Table[ or 'Table'[  -> that table's columns, then its measures;
//   after [  -> measures;          while typing a word      -> functions, the model's own functions, tables,
//                                                              measures and keywords.
// Model names are only ever used as text: as labels and insert text, never as HTML.
(function () {
  "use strict";

  // A sample of common DAX functions for the spike. The product should take the full list from the engine.
  var FUNCTIONS = [
    "ABS", "ADDCOLUMNS", "ALL", "ALLEXCEPT", "ALLNOBLANKROW", "ALLSELECTED", "AND", "AVERAGE", "AVERAGEX", "BLANK",
    "CALCULATE", "CALCULATETABLE", "CALENDAR", "CALENDARAUTO", "CEILING", "COALESCE", "CONCATENATE", "CONCATENATEX",
    "CONTAINSROW", "CONTAINSSTRING", "COUNT", "COUNTA", "COUNTAX", "COUNTBLANK", "COUNTROWS", "COUNTX", "CROSSFILTER",
    "CROSSJOIN", "DATATABLE", "DATE", "DATEADD", "DATEDIFF", "DATESBETWEEN", "DATESINPERIOD", "DATESMTD", "DATESQTD",
    "DATESYTD", "DAY", "DISTINCT", "DISTINCTCOUNT", "DISTINCTCOUNTNOBLANK", "DIVIDE", "EARLIER", "EDATE", "ENDOFMONTH",
    "ENDOFYEAR", "EOMONTH", "EXCEPT", "EXP", "FALSE", "FILTER", "FIND", "FIRSTDATE", "FLOOR", "FORMAT", "GENERATE",
    "GENERATEALL", "GENERATESERIES", "GROUPBY", "HASONEFILTER", "HASONEVALUE", "HOUR", "IF", "IFERROR", "INDEX", "INT",
    "INTERSECT", "ISBLANK", "ISCROSSFILTERED", "ISEMPTY", "ISERROR", "ISFILTERED", "ISINSCOPE", "ISNUMBER", "ISTEXT",
    "KEEPFILTERS", "LASTDATE", "LEFT", "LEN", "LN", "LOG", "LOOKUPVALUE", "LOWER", "MAX", "MAXX", "MEDIAN", "MEDIANX",
    "MID", "MIN", "MINUTE", "MINX", "MOD", "MONTH", "NATURALINNERJOIN", "NATURALLEFTOUTERJOIN", "NEXTMONTH",
    "NEXTYEAR", "NOT", "NOW", "OFFSET", "OR", "PARALLELPERIOD", "POWER", "PREVIOUSMONTH", "PREVIOUSYEAR", "PRODUCT",
    "PRODUCTX", "RAND", "RANDBETWEEN", "RANK", "RANKX", "RELATED", "RELATEDTABLE", "REMOVEFILTERS", "REPLACE", "REPT",
    "RIGHT", "ROUND", "ROUNDDOWN", "ROUNDUP", "ROW", "ROWNUMBER", "SAMEPERIODLASTYEAR", "SEARCH", "SELECTCOLUMNS",
    "SELECTEDMEASURE", "SELECTEDVALUE", "SQRT", "STARTOFMONTH", "STARTOFYEAR", "SUBSTITUTE", "SUM", "SUMMARIZE",
    "SUMMARIZECOLUMNS", "SUMX", "SWITCH", "TIME", "TODAY", "TOPN", "TOTALMTD", "TOTALQTD", "TOTALYTD", "TREATAS",
    "TRIM", "TRUE", "UNION", "UPPER", "USERELATIONSHIP", "USERPRINCIPALNAME", "VALUE", "VALUES", "WEEKDAY", "WEEKNUM",
    "WINDOW", "YEAR"
  ];
  var KEYWORDS = ["VAR", "RETURN", "DEFINE", "EVALUATE", "MEASURE", "COLUMN", "TABLE", "FUNCTION", "ORDER", "BY",
                  "START", "AT", "ASC", "DESC", "IN"];

  var catalog = { tables: [], columns: [], measures: [], functions: [] };
  var byTable = {};  // lower-case table name -> {columns: [...], measures: [...]}
  var lastResult = null;

  function setCatalog(next) {
    catalog = { tables: next.tables || [], columns: next.columns || [], measures: next.measures || [],
                functions: next.functions || [] };
    byTable = {};
    function slot(table) {
      var key = String(table).toLowerCase();
      return (byTable[key] = byTable[key] || { columns: [], measures: [] });
    }
    catalog.columns.forEach(function (c) { slot(c.table).columns.push(c); });
    catalog.measures.forEach(function (m) { slot(m.table).measures.push(m); });
  }

  function isPlainName(name) { return /^[A-Za-z_][A-Za-z0-9_]*$/.test(name); }
  function quoteTable(name) { return "'" + String(name).replace(/'/g, "''") + "'"; }
  function tableRef(name) { return isPlainName(name) ? name : quoteTable(name); }
  function bracket(name) { return String(name).replace(/\]/g, "]]"); }
  function unquote(ref) {
    return ref.charAt(0) === "'" ? ref.slice(1, -1).replace(/''/g, "'") : ref;
  }

  // What the text before the cursor asks for. Only the current line is read, which covers the spike's cases.
  function contextOf(before) {
    var m = before.match(/('(?:[^']|'')+'|[A-Za-z_][\w.]*)\s*\[([^\]]*)$/);
    if (m) { return { kind: "column", table: unquote(m[1]), partial: m[2] }; }
    m = before.match(/\[([^\]]*)$/);
    if (m) { return { kind: "measure", partial: m[1] }; }
    var quotes = (before.replace(/"(?:[^"]|"")*"/g, "").match(/'/g) || []).length;
    m = before.match(/'([^']*)$/);
    if (m && quotes % 2 === 1) { return { kind: "table", partial: m[1] }; }
    m = before.match(/([A-Za-z_][\w.]*)$/);
    return { kind: "word", partial: m ? m[1] : "" };
  }

  function provider(monaco) {
    var Kind = monaco.languages.CompletionItemKind;
    var Rule = monaco.languages.CompletionItemInsertTextRule;
    return {
      triggerCharacters: ["[", "'", "."],
      provideCompletionItems: function (model, position) {
        var started = performance.now();
        var line = model.getLineContent(position.lineNumber);
        var before = line.slice(0, position.column - 1);
        var after = line.slice(position.column - 1);
        var ctx = contextOf(before);
        var range = { startLineNumber: position.lineNumber, endLineNumber: position.lineNumber,
                      startColumn: position.column - ctx.partial.length, endColumn: position.column };
        var items = [];
        function add(label, kind, insertText, detail, sort, snippet) {
          items.push({ label: label, kind: kind, insertText: insertText, detail: detail, sortText: sort + label,
                       range: range, insertTextRules: snippet ? Rule.InsertAsSnippet : undefined });
        }
        var close = after.charAt(0) === "]" ? "" : "]";
        if (ctx.kind === "column") {
          var slot = byTable[String(ctx.table).toLowerCase()] || { columns: [], measures: [] };
          slot.columns.forEach(function (c) {
            add(c.name, Kind.Field, bracket(c.name) + close, "Column in " + c.table + (c.type ? " · " + c.type : ""), "1");
          });
          slot.measures.forEach(function (m) { add(m.name, Kind.Value, bracket(m.name) + close, "Measure in " + m.table, "2"); });
        } else if (ctx.kind === "measure") {
          catalog.measures.forEach(function (m) { add(m.name, Kind.Value, bracket(m.name) + close, "Measure in " + m.table, "1"); });
        } else if (ctx.kind === "table") {
          var endQuote = after.charAt(0) === "'" ? "" : "'";
          catalog.tables.forEach(function (t) { add(t, Kind.Struct, String(t).replace(/'/g, "''") + endQuote, "Table", "1"); });
        } else {
          catalog.measures.forEach(function (m) { add("[" + m.name + "]", Kind.Value, "[" + bracket(m.name) + "]", "Measure in " + m.table, "1"); });
          FUNCTIONS.forEach(function (f) { add(f, Kind.Function, f + "($0)", "DAX function", "2", true); });
          catalog.functions.forEach(function (f) { add(f, Kind.Method, f + "($0)", "Model function", "2", true); });
          catalog.tables.forEach(function (t) { add(t, Kind.Struct, tableRef(t), "Table", "3"); });
          KEYWORDS.forEach(function (k) { add(k, Kind.Keyword, k, "Keyword", "4"); });
        }
        lastResult = { kind: ctx.kind, count: items.length, ms: Math.round((performance.now() - started) * 10) / 10 };
        return { suggestions: items };
      }
    };
  }

  function register(monaco) {
    monaco.languages.register({ id: "dax" });
    monaco.languages.setMonarchTokensProvider("dax", {
      ignoreCase: true,
      keywords: KEYWORDS,
      tokenizer: {
        root: [
          [/\/\/.*$/, "comment"], [/--.*$/, "comment"], [/\/\*/, "comment", "@comment"],
          [/"/, "string", "@string"],
          [/'/, "type", "@table"],
          [/\[/, "variable", "@reference"],
          [/\d+(\.\d+)?([eE][+-]?\d+)?/, "number"],
          [/[A-Za-z_][\w.]*(?=\s*\()/, "predefined"],
          [/[A-Za-z_][\w.]*/, { cases: { "@keywords": "keyword", "@default": "identifier" } }],
          [/[=<>!&|+\-*\/^,;:]+/, "operator"],
          [/[(){}]/, "@brackets"]
        ],
        comment: [[/\*\//, "comment", "@pop"], [/[^*]+/, "comment"], [/\*/, "comment"]],
        string: [[/""/, "string"], [/"/, "string", "@pop"], [/[^"]+/, "string"]],
        table: [[/''/, "type"], [/'/, "type", "@pop"], [/[^']+/, "type"]],
        reference: [[/\]\]/, "variable"], [/\]/, "variable", "@pop"], [/[^\]]+/, "variable"]]
      }
    });
    monaco.languages.setLanguageConfiguration("dax", {
      comments: { lineComment: "//", blockComment: ["/*", "*/"] },
      brackets: [["(", ")"], ["{", "}"]],
      autoClosingPairs: [{ open: "(", close: ")" }, { open: "{", close: "}" }, { open: "[", close: "]" },
                         { open: '"', close: '"', notIn: ["string"] }, { open: "'", close: "'", notIn: ["string"] }]
    });
    monaco.languages.registerCompletionItemProvider("dax", provider(monaco));
    monaco.editor.defineTheme("dax-light", {  // the default theme has no color for function calls
      base: "vs", inherit: true, colors: {},
      rules: [{ token: "predefined", foreground: "795E26" }, { token: "type", foreground: "267F99" },
              { token: "variable", foreground: "001080" }, { token: "keyword", foreground: "0000FF" },
              { token: "string", foreground: "A31515" }, { token: "number", foreground: "098658" },
              { token: "comment", foreground: "008000" }]
    });
  }

  window.Dax = { register: register, setCatalog: setCatalog, contextOf: contextOf, tableRef: tableRef,
                 lastResult: function () { return lastResult; }, functionCount: FUNCTIONS.length };
})();
