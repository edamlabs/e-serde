//! Format-preserving TOML document over `toml_edit`: comments, order and whitespace survive an edit.
//!
//! Values cross the boundary as the same `Node` tree the plain codec uses, so reads here equal `loads`.

use crate::convert::{Node, node_to_py, py_to_node};
use pyo3::exceptions::{PyKeyError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyModule;
use toml_edit::{ArrayOfTables, DocumentMut, InlineTable, Item, Table, Value};

#[derive(FromPyObject)]
enum Part {
    Key(String),
    Index(usize),
}

fn missing(path: &[Part]) -> PyErr {
    let shown: Vec<String> = path
        .iter()
        .map(|part| match part {
            Part::Key(key) => key.clone(),
            Part::Index(index) => index.to_string(),
        })
        .collect();
    PyKeyError::new_err(shown.join("."))
}

fn value_node(value: &Value) -> Node {
    match value {
        Value::String(text) => Node::Str(text.value().clone()),
        Value::Integer(int) => Node::Int(*int.value()),
        Value::Float(float) => Node::Float(*float.value()),
        Value::Boolean(flag) => Node::Bool(*flag.value()),
        Value::Datetime(stamp) => Node::Str(stamp.value().to_string()),
        Value::Array(items) => Node::Seq(items.iter().map(value_node).collect()),
        Value::InlineTable(table) => Node::Map(
            table
                .iter()
                .map(|(key, value)| (key.to_string(), value_node(value)))
                .collect(),
        ),
    }
}

fn item_node(item: &Item) -> Node {
    match item {
        Item::None => Node::Null,
        Item::Value(value) => value_node(value),
        Item::Table(table) => Node::Map(
            table
                .iter()
                .map(|(key, item)| (key.to_string(), item_node(item)))
                .collect(),
        ),
        Item::ArrayOfTables(tables) => Node::Seq(
            tables
                .iter()
                .map(|table| item_node(&Item::Table(table.clone())))
                .collect(),
        ),
    }
}

fn node_value(node: Node) -> Result<Value, String> {
    Ok(match node {
        Node::Null => return Err("TOML cannot represent null".to_string()),
        Node::Bool(flag) => Value::from(flag),
        Node::Int(int) => Value::from(int),
        Node::BigInt(digits) => {
            return Err(format!(
                "TOML cannot hold the integer {digits} (beyond its 64-bit range)"
            ));
        }
        Node::Float(float) => Value::from(float),
        Node::Str(text) => Value::from(text),
        Node::Seq(items) => Value::Array(
            items
                .into_iter()
                .map(node_value)
                .collect::<Result<_, _>>()?,
        ),
        Node::Map(entries) => {
            let mut table = InlineTable::new();
            for (key, value) in entries {
                table.insert(&key, node_value(value)?);
            }
            Value::InlineTable(table)
        }
    })
}

fn node_table(entries: Vec<(String, Node)>) -> Result<Table, String> {
    let mut table = Table::new();
    for (key, value) in entries {
        table.insert(&key, node_item(value)?);
    }
    // ### A table holding only sub-tables stays implicit, or it would print an empty `[header]`.
    table.set_implicit(!table.is_empty() && table.iter().all(|(_, item)| !item.is_value()));
    Ok(table)
}

/// A block of tables becomes `[[array of tables]]`, anything else an inline value.
fn node_item(node: Node) -> Result<Item, String> {
    match node {
        Node::Map(entries) => node_table(entries).map(Item::Table),
        Node::Seq(items)
            if !items.is_empty() && items.iter().all(|i| matches!(i, Node::Map(_))) =>
        {
            let mut tables = ArrayOfTables::new();
            for item in items {
                if let Node::Map(entries) = item {
                    tables.push(node_table(entries)?);
                }
            }
            Ok(Item::ArrayOfTables(tables))
        }
        other => node_value(other).map(Item::Value),
    }
}

/// The replacement inherits the old value's surrounding whitespace and inline comment.
fn keep_decor(old: &Item, new: &mut Item) {
    match (old, new) {
        (Item::Value(old), Item::Value(new)) => *new.decor_mut() = old.decor().clone(),
        (Item::Table(old), Item::Table(new)) => *new.decor_mut() = old.decor().clone(),
        _ => {}
    }
}

/// What `toml_edit` does not keep and the document must give back: it normalises line ends to `\n`,
/// always ends the text with a newline and drops the BOM.
struct Framing {
    bom: bool,
    crlf: bool,
    final_newline: bool,
}

impl Framing {
    fn of(text: &str) -> Self {
        let lines = text.matches('\n').count();
        Self {
            bom: text.starts_with('\u{feff}'),
            crlf: lines > 0 && text.matches("\r\n").count() == lines,
            final_newline: text.is_empty() || text.ends_with('\n'),
        }
    }

    fn apply(&self, rendered: String) -> String {
        let body = if self.final_newline {
            rendered
        } else {
            rendered
                .strip_suffix('\n')
                .map_or(rendered.clone(), str::to_string)
        };
        let body = if self.crlf {
            body.replace("\r\n", "\n").replace('\n', "\r\n")
        } else {
            body
        };
        if self.bom {
            format!("\u{feff}{body}")
        } else {
            body
        }
    }
}

#[pyclass]
pub struct Document {
    doc: DocumentMut,
    framing: Framing,
}

impl Document {
    fn find(&self, path: &[Part]) -> PyResult<&Item> {
        path.iter()
            .try_fold(self.doc.as_item(), |item, part| match part {
                Part::Key(key) => item.get(key.as_str()),
                Part::Index(index) => item.get(*index),
            })
            .ok_or_else(|| missing(path))
    }

    fn find_mut(&mut self, path: &[Part]) -> PyResult<&mut Item> {
        let mut item = self.doc.as_item_mut();
        for part in path {
            let step = match part {
                Part::Key(key) => item.as_table_like_mut().and_then(|t| t.get_mut(key)),
                Part::Index(index) => item.get_mut(*index),
            };
            item = step.ok_or_else(|| missing(path))?;
        }
        Ok(item)
    }
}

#[pymethods]
impl Document {
    #[new]
    fn new(text: &str) -> PyResult<Self> {
        let doc = text
            .trim_start_matches('\u{feff}')
            .parse::<DocumentMut>()
            .map_err(|exc| PyValueError::new_err(exc.to_string()))?;
        Ok(Self {
            doc,
            framing: Framing::of(text),
        })
    }

    fn get<'py>(&self, py: Python<'py>, path: Vec<Part>) -> PyResult<Bound<'py, PyAny>> {
        node_to_py(py, item_node(self.find(&path)?))
    }

    fn is_table(&self, path: Vec<Part>) -> PyResult<bool> {
        Ok(self.find(&path)?.is_table_like())
    }

    fn keys(&self, path: Vec<Part>) -> PyResult<Vec<String>> {
        let table = self
            .find(&path)?
            .as_table_like()
            .ok_or_else(|| missing(&path))?;
        Ok(table.iter().map(|(key, _)| key.to_string()).collect())
    }

    fn set(&mut self, path: Vec<Part>, value: Bound<'_, PyAny>) -> PyResult<()> {
        let mut item = node_item(py_to_node(&value)?).map_err(PyValueError::new_err)?;
        let Some((last, parents)) = path.split_last() else {
            return Err(PyValueError::new_err(
                "the document root cannot be replaced",
            ));
        };
        self.make_parents(parents)?;
        let parent = self.find_mut(parents)?;
        match last {
            Part::Key(key) => {
                let table = parent.as_table_like_mut().ok_or_else(|| missing(&path))?;
                if let Some(slot) = table.get_mut(key) {
                    keep_decor(slot, &mut item);
                    *slot = item;
                } else {
                    table.insert(key, item);
                }
            }
            Part::Index(index) => {
                let slot = parent.get_mut(*index).ok_or_else(|| missing(&path))?;
                keep_decor(slot, &mut item);
                *slot = item;
            }
        }
        Ok(())
    }

    fn delete(&mut self, path: Vec<Part>) -> PyResult<()> {
        let Some((last, parents)) = path.split_last() else {
            return Err(PyValueError::new_err("the document root cannot be deleted"));
        };
        let parent = self.find_mut(parents)?;
        let removed = match last {
            Part::Key(key) => parent
                .as_table_like_mut()
                .and_then(|table| table.remove(key))
                .is_some(),
            Part::Index(index) => match parent {
                Item::ArrayOfTables(tables) => (*index < tables.len())
                    .then(|| tables.remove(*index))
                    .is_some(),
                Item::Value(Value::Array(items)) => (*index < items.len())
                    .then(|| items.remove(*index))
                    .is_some(),
                _ => false,
            },
        };
        removed.then_some(()).ok_or_else(|| missing(&path))
    }

    fn render(&self) -> String {
        self.framing.apply(self.doc.to_string())
    }
}

impl Document {
    /// Missing tables along a key path are created implicit; nothing else is ever invented.
    fn make_parents(&mut self, parents: &[Part]) -> PyResult<()> {
        (0..parents.len()).try_for_each(|depth| {
            let (here, step) = (&parents[..depth], &parents[depth]);
            match step {
                Part::Key(key) => {
                    let table = self
                        .find_mut(here)?
                        .as_table_like_mut()
                        .ok_or_else(|| missing(&parents[..=depth]))?;
                    if !table.contains_key(key) {
                        let mut fresh = Table::new();
                        fresh.set_implicit(true);
                        table.insert(key, Item::Table(fresh));
                    }
                    Ok(())
                }
                Part::Index(_) => self.find(&parents[..=depth]).map(|_| ()),
            }
        })
    }
}

pub fn register(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Document>()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::Framing;

    #[test]
    fn framing_restores_what_toml_edit_normalises() {
        let text = "\u{feff}a = 1\r\nb = 2";
        let framing = Framing::of(text);
        assert_eq!(framing.apply("a = 1\nb = 2\n".to_string()), text);
    }

    #[test]
    fn framing_leaves_mixed_line_ends_as_lf() {
        let framing = Framing::of("a = 1\r\nb = 2\n");
        assert!(!framing.crlf);
    }
}
