import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.jetbrains.kotlin.cli.jvm.compiler.EnvironmentConfigFiles;
import org.jetbrains.kotlin.cli.jvm.compiler.KotlinCoreEnvironment;
import org.jetbrains.kotlin.com.intellij.openapi.util.Disposer;
import org.jetbrains.kotlin.com.intellij.psi.PsiErrorElement;
import org.jetbrains.kotlin.com.intellij.psi.util.PsiTreeUtil;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.psi.KtCallExpression;
import org.jetbrains.kotlin.psi.KtFile;
import org.jetbrains.kotlin.psi.KtNameReferenceExpression;
import org.jetbrains.kotlin.psi.KtNamedFunction;
import org.jetbrains.kotlin.psi.KtPsiFactory;
import org.jetbrains.kotlin.psi.KtQualifiedExpression;
import org.jetbrains.kotlin.psi.KtSuperExpression;

public class ComposeIndex {
    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
            System.err.println("Usage: ComposeIndex <root> [--dirs=a,b] [--source-markers=m1,m2] [--bridges=f1,f2]");
            System.exit(2);
        }
        Path root = Path.of(args[0]);
        List<String> directories = new ArrayList<>();
        List<String> sourceMarkers = new ArrayList<>();
        Set<String> bridgeFunctions = new HashSet<>();

        for (int i = 1; i < args.length; i++) {
            String arg = args[i];
            if (arg.startsWith("--dirs=")) {
                directories.addAll(splitCsv(arg.substring("--dirs=".length())));
            } else if (arg.startsWith("--source-markers=")) {
                sourceMarkers.addAll(splitCsv(arg.substring("--source-markers=".length())));
            } else if (arg.startsWith("--bridges=")) {
                bridgeFunctions.addAll(splitCsv(arg.substring("--bridges=".length())));
            }
        }
        if (directories.isEmpty()) {
            directories.add(".");
        }
        if (sourceMarkers.isEmpty()) {
            sourceMarkers.add("/src/main/kotlin/");
        }

        var lifetime = Disposer.newDisposable();
        try {
            var environment = KotlinCoreEnvironment.createForProduction(
                lifetime, new CompilerConfiguration(), EnvironmentConfigFiles.JVM_CONFIG_FILES
            );
            var factory = new KtPsiFactory(environment.getProject(), false);
            for (String directory : directories) {
                Path target = directory.equals(".") ? root : root.resolve(directory);
                if (!Files.isDirectory(target)) {
                    continue;
                }
                try (var paths = Files.walk(target)) {
                    for (Path path : paths.filter(p -> isTargetKotlin(p, sourceMarkers)).sorted().toList()) {
                        index(factory, root.relativize(path), Files.readString(path), bridgeFunctions);
                    }
                }
            }
        } finally {
            Disposer.dispose(lifetime);
        }
    }

    private static List<String> splitCsv(String raw) {
        if (raw.isEmpty()) {
            return List.of();
        }
        return Arrays.stream(raw.split(","))
            .map(String::trim)
            .filter(item -> !item.isEmpty())
            .toList();
    }

    private static boolean isTargetKotlin(Path path, List<String> sourceMarkers) {
        String normalized = path.toString().replace('\\', '/');
        if (!normalized.endsWith(".kt")) {
            return false;
        }
        for (String marker : sourceMarkers) {
            if (normalized.contains(marker)) {
                return true;
            }
        }
        return false;
    }

    private static void index(KtPsiFactory factory, Path path, String source, Set<String> bridgeFunctions) {
        KtFile file = factory.createFile(path.getFileName().toString(), source);
        int[] lineStarts = java.util.stream.IntStream.concat(
            java.util.stream.IntStream.of(0),
            java.util.stream.IntStream.range(0, source.length()).filter(i -> source.charAt(i) == '\n').map(i -> i + 1)
        ).toArray();
        String name = path.toString().replace('\\', '/');
        for (var error : PsiTreeUtil.findChildrenOfType(file, PsiErrorElement.class)) {
            System.out.printf("ERROR\t%s\t%d%n", name, line(lineStarts, error.getTextOffset()));
        }
        for (var function : PsiTreeUtil.findChildrenOfType(file, KtNamedFunction.class)) {
            var body = function.getBodyExpression();
            if (body == null || function.getName() == null) continue;
            String signature = source.substring(function.getTextRange().getStartOffset(), body.getTextRange().getStartOffset());
            boolean composable = function.getAnnotationEntries().stream().anyMatch(annotation ->
                annotation.getShortName() != null && annotation.getShortName().asString().equals("Composable")
            );
            boolean bridge = bridgeFunctions.contains(function.getName())
                || (function.getName().equals("onCreate") && name.endsWith("Activity.kt"))
                || signature.contains("@Composable");
            if (!composable && !bridge) continue;
            System.out.printf("DECL\t%s\t%s\t%d%n", name, function.getName(), line(lineStarts, function.getTextOffset()));
            for (var call : PsiTreeUtil.findChildrenOfType(body, KtCallExpression.class)) {
                if (call.getParent() instanceof KtQualifiedExpression qualified
                    && qualified.getReceiverExpression() instanceof KtSuperExpression) continue;
                var enclosing = PsiTreeUtil.getParentOfType(call, KtNamedFunction.class);
                if (enclosing != function) continue;
                if (call.getCalleeExpression() instanceof KtNameReferenceExpression callee) {
                    int line = line(lineStarts, call.getTextOffset());
                    int column = call.getTextOffset() - lineStarts[line - 1] + 1;
                    System.out.printf("CALL\t%s\t%d\t%d%n", callee.getReferencedName(), line, column);
                }
            }
        }
    }

    private static int line(int[] lineStarts, int offset) {
        int index = Arrays.binarySearch(lineStarts, offset);
        return index >= 0 ? index + 1 : -index - 1;
    }
}
