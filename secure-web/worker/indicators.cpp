// SPDX-License-Identifier: Apache-2.0
// Fixed indicator adapter. No user-provided native modules, compiler or shell.
#include <trading/ta/ta.hpp>
#include <nlohmann/json.hpp>
#include <iostream>
#include <stdexcept>
#include <cmath>
using namespace trading;
using json = nlohmann::json;
int main() {
    try {
        std::string line;
        if (!std::getline(std::cin, line) || line.size() > 262144) return 2;
        auto input = json::parse(line);
        if (!input.is_array() || input.empty() || input.size() > 1000) return 2;
        detail::Graph graph;
        graph.size = input.size();
        auto src = std::make_unique<detail::TypedNode<double>>();
        src->source = true;
        auto id = graph.add(std::move(src));
        Series<double> close(&graph, id);
        auto sma = ta::sma(close, 20);
        auto ema = ta::ema(close, 50);
        auto rsi = ta::rsi(close, 14);
        auto macd = ta::macd(close, 12, 26, 9);
        if (!sma || !ema || !rsi || !macd) return 3;
        graph.frozen = true;
        for (std::size_t i = 0; i < input.size(); ++i) {
            graph.current = static_cast<std::int64_t>(i);
            if (input[i].is_null()) close.node()->col.set(graph.current, Value<double>{});
            else {
                if (!input[i].is_number()) return 2;
                double d = input[i].get<double>();
                if (!std::isfinite(d) || d <= 0 || d > 1e12) return 2;
                close.node()->col.set_raw(graph.current, d);
            }
            for (auto& node : graph.nodes) if (!node->source) node->evaluate(graph, graph.current);
            for (auto& node : graph.nodes) node->commit();
        }
        auto values = [&](const Series<double>& s) {
            json result = json::array();
            for (std::size_t i = 0; i < input.size(); ++i) {
                auto v = s.node()->get(static_cast<std::int64_t>(i));
                if (v.has_value() && std::isfinite(v.value())) result.push_back(v.value());
                else result.push_back(nullptr);
            }
            return result;
        };
        json out = {{"sma20", values(sma.value())}, {"ema50", values(ema.value())},
                    {"rsi14", values(rsi.value())}, {"macd", values(macd.value().line)},
                    {"signal", values(macd.value().signal)}, {"histogram", values(macd.value().histogram)}};
        std::cout << out.dump() << '\n';
    } catch (const std::exception&) { return 2; }
}
