DOMAIN := wdiff_html
LOCALEDIR := locale
PYSRC := wdiff_html.py

POT_FILE := $(LOCALEDIR)/$(DOMAIN).pot
PO_FILES := $(wildcard $(LOCALEDIR)/*/LC_MESSAGES/$(DOMAIN).po)
MO_FILES := $(patsubst %.po,%.mo,$(PO_FILES))

.PHONY: all pot compile clean

all: compile

$(POT_FILE): $(PYSRC)
	@mkdir -p $(LOCALEDIR)
	xgettext --language=Python --keyword=_ --output=$@ $^

pot: $(POT_FILE)

compile: $(POT_FILE)
	@if [ -z "$(PO_FILES)" ]; then \
		echo "No .po files found under $(LOCALEDIR); nothing to compile."; \
	else \
		for po in $(PO_FILES); do \
			mo=$${po%.po}.mo; \
			mkdir -p $${mo%/*}; \
			msgfmt "$$po" -o "$$mo"; \
			echo "Compiled $$po -> $$mo"; \
		done; \
	fi

clean:
	rm -f $(POT_FILE) $(MO_FILES)
